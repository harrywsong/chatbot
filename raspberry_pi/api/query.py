"""Query endpoints: /query (legacy full chat), /chat (user-Ollama proxy), /retrieve (RAG-only)."""
import logging
import asyncio
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends, Request
from pydantic import BaseModel
from uuid import UUID
from datetime import datetime

from services.chatbot_service import ChatbotService, OllamaGenerationClient
from services.rag_engine import RAGEngine, OllamaError
from services.conversation_manager import ConversationManager
from services.user_service import UserService
from services.text_analyzer import TextAnalyzer
from database.chunk_store import ChunkStore
from models.response import ValidationError, ServiceUnavailableError
from models.conversation import UnauthorizedError
from models.user import InvalidUserError, validate_user_id
from database.connection import get_db_connection

logger = logging.getLogger(__name__)

router = APIRouter()

# Request queue for resource constraint management
request_queue = asyncio.Queue()
processing_lock = asyncio.Lock()


class QueryRequest(BaseModel):
    """Request model for user query."""
    query: str
    user_id: int
    conversation_id: str  # Accept as string, will convert to UUID
    top_k: int = 5


class DocumentMetadataResponse(BaseModel):
    """Response model for document metadata."""
    id: UUID
    filename: str
    file_type: str


class ResponseData(BaseModel):
    """Response data model."""
    answer: str
    sources: List[DocumentMetadataResponse]
    confidence: float
    query_language: str
    response_language: str


class QueryResponse(BaseModel):
    """Response model for query."""
    conversation_id: UUID
    response: ResponseData
    timestamp: datetime


def get_chatbot_service() -> ChatbotService:
    """Dependency to get ChatbotService instance."""
    import os
    db = get_db_connection()
    
    # Get models from environment
    embedding_model = os.getenv('OLLAMA_EMBEDDING_MODEL', 'bge-m3')
    generation_model = os.getenv('OLLAMA_CHAT_MODEL', 'qwen2.5:3b')
    
    # Initialize dependencies
    chunk_store = ChunkStore(db)
    rag_engine = RAGEngine(chunk_store=chunk_store, embedding_model=embedding_model)
    text_analyzer = TextAnalyzer()
    conversation_manager = ConversationManager(db)
    user_service = UserService(db)
    
    # Create chatbot service
    chatbot_service = ChatbotService(
        rag_engine=rag_engine,
        text_analyzer=text_analyzer,
        conversation_manager=conversation_manager,
        user_service=user_service,
        generation_model=generation_model
    )
    
    return chatbot_service


async def process_query_with_queue(
    request: QueryRequest,
    chatbot_service: ChatbotService
) -> QueryResponse:
    """
    Process query with request queuing for resource management.
    
    Args:
        request: QueryRequest with query, user_id, conversation_id
        chatbot_service: ChatbotService instance
        
    Returns:
        QueryResponse with answer and sources
    """
    # Add to queue
    await request_queue.put((request, chatbot_service))
    
    # Process with lock to ensure sequential processing
    async with processing_lock:
        # Get from queue
        queued_request, service = await request_queue.get()
        
        try:
            # Convert conversation_id string to UUID
            conversation_uuid = UUID(queued_request.conversation_id)
            
            # Process query (run in thread pool since it's CPU-bound)
            loop = asyncio.get_event_loop()
            chat_response = await loop.run_in_executor(
                None,
                service.handle_query,
                queued_request.query,
                queued_request.user_id,
                conversation_uuid,
                queued_request.top_k
            )
            
            # Convert to API response format
            return QueryResponse(
                conversation_id=chat_response.conversation_id,
                response=ResponseData(
                    answer=chat_response.response.answer,
                    sources=[
                        DocumentMetadataResponse(
                            id=source.id,
                            filename=source.filename,
                            file_type=source.file_type
                        )
                        for source in chat_response.response.sources
                    ],
                    confidence=chat_response.response.confidence,
                    query_language=chat_response.response.query_language,
                    response_language=chat_response.response.response_language
                ),
                timestamp=chat_response.timestamp
            )
        finally:
            request_queue.task_done()


@router.post("/query", response_model=QueryResponse)
async def submit_query(
    request: QueryRequest,
    chatbot_service: ChatbotService = Depends(get_chatbot_service)
):
    """
    Submit a user query and get response.
    
    This endpoint:
    - Validates the query and user_id
    - Verifies user owns the conversation
    - Retrieves relevant context from user's documents only
    - Generates response using conversation history
    - Stores query and response in conversation
    - Returns response with source citations
    
    Requests are queued and processed sequentially to manage resource constraints.
    
    Args:
        request: QueryRequest with query, user_id, conversation_id, and optional top_k
        chatbot_service: ChatbotService dependency
        
    Returns:
        QueryResponse with answer, sources, and metadata
        
    Raises:
        HTTPException 400: If query is empty or user_id is invalid
        HTTPException 403: If user is not authorized to access conversation
        HTTPException 503: If Ollama service is unavailable
    """
    try:
        # Log the incoming request for debugging
        logger.info(f"Received query request: query='{request.query[:50]}...', user_id={request.user_id}, conversation_id={request.conversation_id}")
        
        # Process query with queuing
        response = await process_query_with_queue(request, chatbot_service)
        
        logger.info(
            f"Successfully processed query for user {request.user_id}, "
            f"conversation {request.conversation_id}"
        )
        
        return response
        
    except ValidationError as e:
        logger.warning(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except InvalidUserError as e:
        logger.warning(f"Invalid user_id in query: {request.user_id}")
        raise HTTPException(status_code=400, detail=str(e))
    except UnauthorizedError as e:
        logger.warning(
            f"Unauthorized query attempt: user {request.user_id} tried to query "
            f"conversation {request.conversation_id}"
        )
        raise HTTPException(status_code=403, detail=str(e))
    except ServiceUnavailableError as e:
        logger.error(f"Service unavailable: {e}")
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to process query: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ---------------------------------------------------------------------------
# /chat — Full RAG + generation, proxying LLM calls to the user's own machine.
# Users only need Ollama installed with OLLAMA_HOST=0.0.0.0 and the model pulled.
# ---------------------------------------------------------------------------

@router.post("/chat", response_model=QueryResponse)
async def chat(
    http_request: Request,
    request: QueryRequest,
):
    """
    Full RAG + LLM generation endpoint.

    The Pi handles embeddings and vector search; LLM generation is delegated to
    the client's own Ollama instance (requires OLLAMA_HOST=0.0.0.0 on the user's
    machine so it listens on the LAN).

    Client IP is detected from X-Forwarded-For (if behind a proxy) or the raw
    connection address.
    """
    import os

    forwarded_for = http_request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    client_ip = forwarded_for or http_request.client.host
    ollama_port = os.getenv("OLLAMA_PORT", "11434")
    user_ollama_url = f"http://{client_ip}:{ollama_port}"

    logger.info(f"Chat request from {client_ip}, proxying generation to {user_ollama_url}")

    db = get_db_connection()
    embedding_model = os.getenv("OLLAMA_EMBEDDING_MODEL", "bge-m3")
    generation_model = os.getenv("OLLAMA_CHAT_MODEL", "qwen2.5:3b")

    chunk_store = ChunkStore(db)
    rag_engine = RAGEngine(chunk_store=chunk_store, embedding_model=embedding_model)
    text_analyzer = TextAnalyzer()
    conversation_manager = ConversationManager(db)
    user_service = UserService(db)
    ollama_client = OllamaGenerationClient(base_url=user_ollama_url)

    chatbot_service = ChatbotService(
        rag_engine=rag_engine,
        text_analyzer=text_analyzer,
        conversation_manager=conversation_manager,
        user_service=user_service,
        ollama_client=ollama_client,
        generation_model=generation_model,
    )

    try:
        return await process_query_with_queue(request, chatbot_service)
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except InvalidUserError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except UnauthorizedError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ServiceUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"Chat endpoint failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


# ---------------------------------------------------------------------------
# /retrieve — RAG retrieval only (no LLM generation)
# ---------------------------------------------------------------------------

class RetrieveRequest(BaseModel):
    query: str
    user_id: int
    top_k: int = 5


class ChunkInfo(BaseModel):
    text_content: str
    document_id: UUID
    chunk_index: int
    languages: List[str]
    similarity_score: float
    document_filename: Optional[str] = None
    document_file_type: Optional[str] = None


class RetrieveResponse(BaseModel):
    chunks: List[ChunkInfo]
    retrieval_time: float
    user_id: int
    query_language: str


def get_rag_engine() -> RAGEngine:
    """Dependency to get a RAGEngine instance."""
    import os
    db = get_db_connection()
    embedding_model = os.getenv('OLLAMA_EMBEDDING_MODEL', 'bge-m3')
    chunk_store = ChunkStore(db)
    return RAGEngine(chunk_store=chunk_store, embedding_model=embedding_model)


@router.post("/retrieve", response_model=RetrieveResponse)
async def retrieve_context(
    request: RetrieveRequest,
    rag_engine: RAGEngine = Depends(get_rag_engine)
):
    """
    Retrieve relevant document chunks for a query without generating an LLM response.

    The local_service on the user's machine calls this endpoint to get context,
    then passes that context to its own local Ollama instance for generation.
    """
    try:
        if not request.query or not request.query.strip():
            raise HTTPException(status_code=400, detail="Query cannot be empty")

        validate_user_id(request.user_id)

        text_analyzer = TextAnalyzer()
        query_language = text_analyzer.detect_query_language(request.query)

        loop = asyncio.get_event_loop()
        retrieval_result = await loop.run_in_executor(
            None,
            rag_engine.retrieve_context,
            request.query,
            request.user_id,
            request.top_k
        )

        chunks_out = []
        for cr in retrieval_result.chunks:
            chunks_out.append(ChunkInfo(
                text_content=cr.chunk.text_content,
                document_id=cr.chunk.document_id,
                chunk_index=cr.chunk.chunk_index,
                languages=cr.chunk.languages,
                similarity_score=cr.similarity_score,
                document_filename=cr.document_metadata.filename if cr.document_metadata else None,
                document_file_type=cr.document_metadata.file_type if cr.document_metadata else None,
            ))

        return RetrieveResponse(
            chunks=chunks_out,
            retrieval_time=retrieval_result.retrieval_time,
            user_id=request.user_id,
            query_language=query_language
        )

    except InvalidUserError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except OllamaError as e:
        logger.error(f"Embedding service unavailable: {e}")
        raise HTTPException(status_code=503, detail=f"Embedding service unavailable: {e}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Retrieve failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")
