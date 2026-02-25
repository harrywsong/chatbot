"""Document upload endpoint for Processing Server."""
import os
import logging
import tempfile
from typing import Optional
from datetime import datetime
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from pydantic import BaseModel

from services.document_processor import DocumentProcessor, UnsupportedFormatError, ProcessingError
from services.embedding_generator import EmbeddingGenerator, EmbeddingError
from database.chunk_store import ChunkStore
from database.connection import DatabaseConnection
from models.user import InvalidUserError

logger = logging.getLogger(__name__)

router = APIRouter()


class UploadResponse(BaseModel):
    """Response model for document upload."""
    status: str
    document_id: str
    user_id: int
    filename: str
    chunks_created: int
    detected_languages: list[str]
    processing_time: float
    message: str


@router.post("/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    user_id: int = Form(...)
):
    """
    Upload and process a document with user_id assignment.
    
    This endpoint:
    1. Validates user_id (must be 1, 2, or 3)
    2. Processes the uploaded file (PDF, image, or text)
    3. Generates embeddings for all chunks
    4. Stores chunks and embeddings in the database
    5. Returns processing status and document ID
    
    Args:
        file: Uploaded file (PDF, image, or text)
        user_id: ID of the user uploading the document (1=harry, 2=ryan, 3=mom)
        
    Returns:
        UploadResponse with processing status and metadata
        
    Raises:
        HTTPException 400: Invalid user_id or unsupported file format
        HTTPException 500: Processing or embedding generation failed
    """
    # Verify running on Processing Server
    processing_server_env = os.getenv('PROCESSING_SERVER', '').lower()
    if processing_server_env != 'true':
        logger.error(f"Upload endpoint called but not running on Processing Server (env={processing_server_env})")
        raise HTTPException(
            status_code=500,
            detail="CRITICAL: This endpoint must run ONLY on Processing Server (RTX 4080 PC)"
        )
    
    # Validate user_id
    if user_id not in (1, 2, 3):
        logger.warning(f"Invalid user_id received: {user_id}")
        raise HTTPException(
            status_code=400,
            detail=f"Invalid user_id: {user_id}. Must be 1 (harry), 2 (ryan), or 3 (mom)"
        )
    
    # Determine file type from filename
    filename = file.filename or "unknown"
    file_extension = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    
    # Map extensions to file types
    IMAGE_EXTENSIONS = {'jpg', 'jpeg', 'png', 'gif', 'webp', 'bmp', 'tiff'}
    if file_extension == 'pdf':
        file_type = 'pdf'
    elif file_extension in ('txt', 'text'):
        file_type = 'text'
    elif file_extension in IMAGE_EXTENSIONS:
        file_type = file_extension  # passed through to DocumentProcessor
    else:
        logger.warning(f"Unsupported file extension: {file_extension}")
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file format: '{file_extension}'. "
                f"Supported formats: pdf, txt, "
                f"{', '.join(sorted(IMAGE_EXTENSIONS))}."
            )
        )
    
    # Save uploaded file to temporary location
    temp_file_path = None
    try:
        # Create temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=f".{file_extension}") as temp_file:
            temp_file_path = temp_file.name
            # Write uploaded content to temp file
            content = await file.read()
            temp_file.write(content)
        
        logger.info(
            f"Processing upload: filename={filename}, user_id={user_id}, "
            f"file_type={file_type}, size={len(content)} bytes"
        )
        
        # Initialize services
        document_processor = DocumentProcessor()
        
        # Initialize embedding generator with Ollama host from environment
        ollama_host = os.getenv('OLLAMA_HOST', 'http://localhost:11434')
        embedding_model = os.getenv('OLLAMA_EMBEDDING_MODEL', 'nomic-embed-text')
        from services.embedding_generator import OllamaClient
        ollama_client = OllamaClient(base_url=ollama_host)
        embedding_generator = EmbeddingGenerator(ollama_client=ollama_client, model_name=embedding_model)
        
        db_connection = DatabaseConnection()
        chunk_store = ChunkStore(db_connection)
        
        # Process the document
        try:
            processing_result = document_processor.process_file(
                file_path=temp_file_path,
                file_type=file_type,
                user_id=user_id
            )
        except InvalidUserError as e:
            logger.error(f"Invalid user_id during processing: {e}")
            raise HTTPException(status_code=400, detail=str(e))
        except UnsupportedFormatError as e:
            logger.error(f"Unsupported format: {e}")
            raise HTTPException(status_code=400, detail=str(e))
        except ProcessingError as e:
            logger.error(f"Processing failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Document processing failed: {str(e)}"
            )
        
        # Store document metadata
        try:
            chunk_store.store_document(processing_result.metadata, user_id)
        except Exception as e:
            logger.error(f"Failed to store document metadata: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to store document metadata: {str(e)}"
            )
        
        # Generate embeddings for all chunks
        embeddings = []
        try:
            for chunk in processing_result.chunks:
                embedding_result = embedding_generator.generate_embedding(
                    text=chunk.text_content,
                    chunk_id=str(chunk.id),
                    languages=chunk.languages,
                    user_id=user_id
                )
                embeddings.append(embedding_result.embedding)
        except InvalidUserError as e:
            logger.error(f"Invalid user_id during embedding generation: {e}")
            raise HTTPException(status_code=400, detail=str(e))
        except EmbeddingError as e:
            logger.error(f"Embedding generation failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Embedding generation failed: {str(e)}"
            )
        
        # Store chunks and embeddings
        try:
            chunk_store.store_chunks(
                chunks=processing_result.chunks,
                embeddings=embeddings,
                user_id=user_id
            )
        except Exception as e:
            logger.error(f"Failed to store chunks: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to store chunks and embeddings: {str(e)}"
            )
        
        # Clean up
        db_connection.close()
        embedding_generator.close()
        
        logger.info(
            f"Successfully processed document {processing_result.document_id} "
            f"for user {user_id}: {len(processing_result.chunks)} chunks created"
        )
        
        return UploadResponse(
            status="success",
            document_id=str(processing_result.document_id),
            user_id=user_id,
            filename=filename,
            chunks_created=len(processing_result.chunks),
            detected_languages=processing_result.detected_languages,
            processing_time=processing_result.processing_time,
            message=f"Document processed successfully with {len(processing_result.chunks)} chunks"
        )
        
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        logger.error(f"Unexpected error during upload: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected error during document upload: {str(e)}"
        )
    finally:
        # Clean up temporary file
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.unlink(temp_file_path)
            except Exception as e:
                logger.warning(f"Failed to delete temporary file {temp_file_path}: {e}")
