"""
Chatbot Service for Query Handling with User and Conversation Context

This module provides the ChatbotService class that orchestrates the complete
query flow: language detection, conversation history loading, context retrieval,
prompt construction, response generation, and conversation history storage.
"""

import logging
from datetime import datetime
from typing import Optional, List
from uuid import UUID
import httpx

from .rag_engine import RAGEngine, OllamaError
from .conversation_manager import ConversationManager
from .user_service import UserService
from .text_analyzer import TextAnalyzer
from models.response import (
    Response,
    ChatResponse,
    ValidationError,
    ServiceUnavailableError
)
from models.user import validate_user_id, InvalidUserError
from models.conversation import UnauthorizedError
from models.document import DocumentMetadata

logger = logging.getLogger(__name__)


class OllamaGenerationClient:
    """
    Client for Ollama text generation service on Raspberry Pi.
    
    Handles communication with Ollama API for response generation.
    """
    
    def __init__(self, base_url: str = "http://localhost:11434", timeout: float = 180.0):
        """
        Initialize Ollama generation client.
        
        Args:
            base_url: Base URL for Ollama service (default: http://localhost:11434)
            timeout: Request timeout in seconds (default: 180.0)
        """
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.client = httpx.Client(timeout=timeout)
        logger.info(f"OllamaGenerationClient initialized with base_url={base_url}")
    
    def generate(self, prompt: str, model: str, system: Optional[str] = None) -> str:
        """
        Generate text response using specified model.
        
        Args:
            prompt: User prompt
            model: Name of the generation model
            system: Optional system prompt
            
        Returns:
            Generated text response
            
        Raises:
            OllamaError: If generation fails
        """
        try:
            payload = {
                "model": model,
                "prompt": prompt,
                "stream": False
            }
            
            if system:
                payload["system"] = system
            
            response = self.client.post(
                f"{self.base_url}/api/generate",
                json=payload
            )
            
            if response.status_code != 200:
                raise OllamaError(
                    f"Ollama API returned status {response.status_code}: {response.text}"
                )
            
            data = response.json()
            
            if "response" not in data:
                raise OllamaError(f"No response in data: {data}")
            
            return data["response"]
            
        except httpx.TimeoutException as e:
            raise OllamaError(f"Request timeout: {e}")
        except httpx.RequestError as e:
            raise OllamaError(f"Request failed: {e}")
        except Exception as e:
            raise OllamaError(f"Unexpected error: {e}")
    
    def health_check(self) -> bool:
        """
        Check if Ollama service is available.
        
        Returns:
            True if service is healthy, False otherwise
        """
        try:
            response = self.client.get(f"{self.base_url}/api/tags", timeout=5.0)
            return response.status_code == 200
        except Exception:
            return False
    
    def close(self):
        """Close the HTTP client."""
        self.client.close()


class ChatbotService:
    """
    Main orchestration service for query handling with user and conversation context.
    
    This service runs on the Raspberry Pi and coordinates:
    - UTF-8 query validation
    - Language detection via TextAnalyzer
    - Conversation history loading via ConversationManager
    - Context retrieval via RAGEngine (filtered by user_id)
    - Prompt construction with query + context + history
    - Response generation via Ollama in query language
    - Conversation history storage
    - Source citation inclusion
    - Error handling for all failure scenarios
    
    CRITICAL: All operations enforce strict user isolation. Users can ONLY
    access their own conversations and documents.
    """
    
    def __init__(
        self,
        rag_engine: RAGEngine,
        text_analyzer: TextAnalyzer,
        conversation_manager: ConversationManager,
        user_service: UserService,
        ollama_client: Optional[OllamaGenerationClient] = None,
        generation_model: str = "llama2"
    ):
        """
        Initialize chatbot service.
        
        Args:
            rag_engine: RAGEngine instance for context retrieval
            text_analyzer: TextAnalyzer instance for language detection
            conversation_manager: ConversationManager instance for conversation handling
            user_service: UserService instance for user session management
            ollama_client: OllamaGenerationClient instance (creates default if None)
            generation_model: Name of the generation model (default: llama2)
        """
        self.rag_engine = rag_engine
        self.text_analyzer = text_analyzer
        self.conversation_manager = conversation_manager
        self.user_service = user_service
        self.ollama_client = ollama_client or OllamaGenerationClient()
        self.generation_model = generation_model
        
        logger.info(
            f"ChatbotService initialized with generation_model={generation_model}"
        )
    
    def handle_query(
        self,
        query: str,
        user_id: int,
        conversation_id: UUID,
        top_k: int = 5
    ) -> ChatResponse:
        """
        Handle user query and return response.
        
        This method orchestrates the complete query flow:
        1. Validates query is non-empty with UTF-8 support
        2. Validates user_id (must be 1, 2, or 3)
        3. Verifies user owns the conversation
        4. Detects query language
        5. Loads conversation history
        6. Retrieves relevant context (filtered by user_id)
        7. Constructs prompt with query + context + history
        8. Generates response in query language via Ollama
        9. Stores query and response in conversation history
        10. Returns response with source citations
        
        Args:
            query: User query text (UTF-8 encoded)
            user_id: ID of the user submitting the query (1, 2, or 3)
            conversation_id: ID of the conversation
            top_k: Number of context chunks to retrieve (default: 5)
            
        Returns:
            ChatResponse with answer, sources, and conversation ID
            
        Raises:
            ValidationError: If query is empty or whitespace-only
            InvalidUserError: If user_id is not 1, 2, or 3
            UnauthorizedError: If conversation doesn't belong to user
            ServiceUnavailableError: If Ollama is down
        """
        # 1. Validate query (UTF-8 support is automatic in Python 3)
        if not query or not query.strip():
            raise ValidationError("Query cannot be empty")
        
        # 2. Validate user_id
        validate_user_id(user_id)
        
        logger.info(
            f"Handling query for user {user_id}, conversation {conversation_id}, "
            f"query length={len(query)}"
        )
        
        # 3. Verify conversation ownership (will raise UnauthorizedError if not owned)
        self.conversation_manager.get_conversation_history(conversation_id, user_id)
        
        # 4. Check Ollama service availability
        if not self.ollama_client.health_check():
            raise ServiceUnavailableError(
                "Ollama service is currently unavailable. Please check the service status."
            )
        
        # 5. Detect query language
        query_language = self.text_analyzer.detect_query_language(query)
        logger.debug(f"Detected query language: {query_language}")
        
        # 6. Load conversation history
        conversation_history = self.conversation_manager.get_conversation_history(
            conversation_id, user_id
        )
        logger.debug(f"Loaded {len(conversation_history)} messages from conversation history")
        
        # 7. Retrieve relevant context (filtered by user_id)
        try:
            retrieval_result = self.rag_engine.retrieve_context(
                query=query,
                user_id=user_id,
                top_k=top_k
            )
        except OllamaError as e:
            logger.error(f"Failed to retrieve context: {e}")
            raise ServiceUnavailableError(
                f"Failed to retrieve context: {e}"
            )
        
        # 8. Handle no relevant chunks found
        if not retrieval_result.chunks:
            logger.info(f"No relevant chunks found for user {user_id} query")
            response = Response(
                answer="I couldn't find any relevant information in the uploaded documents to answer your question.",
                sources=[],
                confidence=0.0,
                query_language=query_language,
                response_language=query_language
            )
            
            # Store query and response in conversation history
            self.conversation_manager.add_message(
                conversation_id=conversation_id,
                user_id=user_id,
                role='user',
                content=query
            )
            self.conversation_manager.add_message(
                conversation_id=conversation_id,
                user_id=user_id,
                role='assistant',
                content=response.answer,
                sources=[]
            )
            
            return ChatResponse(
                conversation_id=conversation_id,
                response=response,
                timestamp=datetime.now()
            )
        
        # 9. Construct prompt with query + context + history (preserving Unicode)
        prompt = self._construct_prompt(
            query=query,
            retrieval_result=retrieval_result,
            conversation_history=conversation_history,
            query_language=query_language
        )
        
        # 10. Generate response via Ollama
        try:
            system_prompt = self._get_system_prompt(query_language)
            answer = self.ollama_client.generate(
                prompt=prompt,
                model=self.generation_model,
                system=system_prompt
            )
        except OllamaError as e:
            logger.error(f"Failed to generate response: {e}")
            raise ServiceUnavailableError(
                f"Failed to generate response: {e}"
            )
        
        # 11. Extract source documents
        sources = self._extract_sources(retrieval_result)
        
        # 12. Create response object
        response = Response(
            answer=answer,
            sources=sources,
            confidence=self._calculate_confidence(retrieval_result),
            query_language=query_language,
            response_language=query_language
        )
        
        # 13. Store query and response in conversation history
        self.conversation_manager.add_message(
            conversation_id=conversation_id,
            user_id=user_id,
            role='user',
            content=query
        )
        
        source_ids = [str(source.id) for source in sources]
        self.conversation_manager.add_message(
            conversation_id=conversation_id,
            user_id=user_id,
            role='assistant',
            content=response.answer,
            sources=source_ids if source_ids else None
        )
        
        logger.info(
            f"Successfully handled query for user {user_id}, "
            f"retrieved {len(retrieval_result.chunks)} chunks, "
            f"generated response length={len(answer)}"
        )
        
        return ChatResponse(
            conversation_id=conversation_id,
            response=response,
            timestamp=datetime.now()
        )
    
    def _construct_prompt(
        self,
        query: str,
        retrieval_result,
        conversation_history: List,
        query_language: str
    ) -> str:
        """
        Construct prompt with query + retrieved context + conversation history.
        
        Preserves all Unicode characters throughout.
        
        Args:
            query: User query
            retrieval_result: RetrievalResult with retrieved chunks
            conversation_history: List of Message objects
            query_language: Detected query language
            
        Returns:
            Constructed prompt string with full Unicode support
        """
        # Build conversation history context (last 5 messages for context)
        history_context = ""
        if conversation_history:
            recent_history = conversation_history[-5:]  # Last 5 messages
            history_lines = []
            for msg in recent_history:
                role_label = "User" if msg.role == "user" else "Assistant"
                history_lines.append(f"{role_label}: {msg.content}")
            history_context = "\n".join(history_lines)
        
        # Build retrieved context
        context_parts = []
        for i, chunk_result in enumerate(retrieval_result.chunks, 1):
            context_parts.append(
                f"[Document {i}]\n{chunk_result.chunk.text_content}\n"
            )
        retrieved_context = "\n".join(context_parts)
        
        # Construct full prompt
        prompt_parts = []
        
        if history_context:
            prompt_parts.append("Previous conversation:")
            prompt_parts.append(history_context)
            prompt_parts.append("")
        
        prompt_parts.append("Retrieved information:")
        prompt_parts.append(retrieved_context)
        prompt_parts.append("")
        prompt_parts.append("User question:")
        prompt_parts.append(query)
        prompt_parts.append("")
        prompt_parts.append(
            "Please answer the user's question based on the retrieved information above. "
            "If the information is not sufficient to answer the question, say so. "
            "Include references to the document numbers you used."
        )
        
        return "\n".join(prompt_parts)
    
    def _get_system_prompt(self, query_language: str) -> str:
        """
        Get system prompt for the specified language.
        
        Args:
            query_language: Language code (ko, en, ja, zh)
            
        Returns:
            System prompt string
        """
        if query_language == 'ko':
            return (
                "당신은 문서 기반 질문 답변 시스템입니다. "
                "제공된 문서 정보를 바탕으로 사용자의 질문에 한국어로 답변하세요. "
                "정보가 불충분하면 솔직하게 말하세요."
            )
        elif query_language == 'ja':
            return (
                "あなたは文書ベースの質問応答システムです。"
                "提供された文書情報に基づいて、ユーザーの質問に日本語で答えてください。"
                "情報が不十分な場合は正直に伝えてください。"
            )
        elif query_language == 'zh':
            return (
                "您是一个基于文档的问答系统。"
                "请根据提供的文档信息用中文回答用户的问题。"
                "如果信息不足，请如实告知。"
            )
        else:  # Default to English
            return (
                "You are a document-based question answering system. "
                "Answer the user's question based on the provided document information. "
                "If the information is insufficient, say so honestly."
            )
    
    def _extract_sources(self, retrieval_result) -> List[DocumentMetadata]:
        """
        Extract unique source documents from retrieval result.
        
        Args:
            retrieval_result: RetrievalResult with chunks
            
        Returns:
            List of unique DocumentMetadata objects
        """
        seen_doc_ids = set()
        sources = []
        
        for chunk_result in retrieval_result.chunks:
            doc_id = chunk_result.chunk.document_id
            if doc_id not in seen_doc_ids and chunk_result.document_metadata:
                seen_doc_ids.add(doc_id)
                sources.append(chunk_result.document_metadata)
        
        return sources
    
    def _calculate_confidence(self, retrieval_result) -> float:
        """
        Calculate confidence score based on retrieval results.
        
        Args:
            retrieval_result: RetrievalResult with chunks and scores
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        if not retrieval_result.chunks:
            return 0.0
        
        # Use average similarity score as confidence
        avg_score = sum(
            chunk.similarity_score for chunk in retrieval_result.chunks
        ) / len(retrieval_result.chunks)
        
        # Normalize to 0-1 range (cosine similarity is already -1 to 1, but typically 0-1)
        return max(0.0, min(1.0, avg_score))
    
    def create_user_session(self, user_id: int):
        """
        Create a user session.
        
        Args:
            user_id: ID of the user (1, 2, or 3)
            
        Returns:
            UserSession object
            
        Raises:
            InvalidUserError: If user_id is not 1, 2, or 3
        """
        return self.user_service.create_session(user_id)
    
    def end_user_session(self, session_id: UUID) -> None:
        """
        End a user session (logout).
        
        Args:
            session_id: ID of the session to end
        """
        self.user_service.terminate_session(session_id)
        logger.info(f"Ended user session {session_id}")
    
    def close(self):
        """Close all client connections."""
        self.rag_engine.close()
        self.ollama_client.close()
