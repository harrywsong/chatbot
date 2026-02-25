"""Batch processing endpoint for directory-based document processing."""
import os
import logging
import hashlib
from pathlib import Path
from typing import AsyncGenerator
from datetime import datetime
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import json

from database.connection import DatabaseConnection
from services.document_processor import DocumentProcessor, UnsupportedFormatError, ProcessingError
from services.embedding_generator import EmbeddingGenerator
from models.user import validate_user_id, InvalidUserError

logger = logging.getLogger(__name__)

router = APIRouter()


class BatchProcessRequest(BaseModel):
    """Request model for batch processing."""
    user_id: int
    directory_path: str


def get_file_hash(file_path: str) -> str:
    """
    Calculate SHA256 hash of file for duplicate detection.
    
    Args:
        file_path: Path to file
        
    Returns:
        Hex string of file hash
    """
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def is_file_processed(db, user_id: int, file_hash: str) -> bool:
    """
    Check if file has already been processed for this user.
    
    Args:
        db: Database connection
        user_id: User ID
        file_hash: SHA256 hash of file
        
    Returns:
        True if file already processed, False otherwise
    """
    query = """
        SELECT COUNT(*) as count
        FROM documents
        WHERE user_id = %s AND file_hash = %s
    """
    result = db.execute_query(query, (user_id, file_hash))
    return result[0]['count'] > 0 if result else False


def get_supported_files(directory_path: str) -> list:
    """
    Get list of supported files in directory.
    
    Args:
        directory_path: Path to directory
        
    Returns:
        List of file paths
    """
    supported_extensions = {
        '.pdf', '.txt',
        '.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.tiff',
    }
    
    files = []
    directory = Path(directory_path)
    
    if not directory.exists():
        raise ValueError(f"Directory does not exist: {directory_path}")
    
    if not directory.is_dir():
        raise ValueError(f"Path is not a directory: {directory_path}")
    
    for file_path in directory.iterdir():
        if file_path.is_file() and file_path.suffix.lower() in supported_extensions:
            files.append(str(file_path))
    
    return sorted(files)


async def process_directory_stream(
    user_id: int,
    directory_path: str
) -> AsyncGenerator[str, None]:
    """
    Stream processing progress for directory batch processing.
    
    Args:
        user_id: User ID
        directory_path: Path to directory containing files
        
    Yields:
        Server-Sent Events (SSE) formatted progress updates
    """
    import asyncio
    
    db = DatabaseConnection()
    doc_processor = DocumentProcessor()
    
    # Initialize embedding generator with Ollama host from environment
    ollama_host = os.getenv('OLLAMA_HOST', 'http://localhost:11434')
    embedding_model = os.getenv('OLLAMA_EMBEDDING_MODEL', 'nomic-embed-text')
    from services.embedding_generator import OllamaClient
    ollama_client = OllamaClient(base_url=ollama_host)
    embedding_generator = EmbeddingGenerator(ollama_client=ollama_client, model_name=embedding_model)
    
    try:
        # Get list of files
        files = get_supported_files(directory_path)
        total_files = len(files)
        
        # Send start event
        yield f"data: {json.dumps({'type': 'start', 'total_files': total_files})}\n\n"
        await asyncio.sleep(0)  # Force flush
        
        for file_path in files:
            filename = os.path.basename(file_path)
            
            try:
                # Send processing event
                yield f"data: {json.dumps({'type': 'processing', 'filename': filename})}\n\n"
                await asyncio.sleep(0)  # Force flush
                
                # Calculate file hash
                file_hash = get_file_hash(file_path)
                
                # Check if already processed
                if is_file_processed(db, user_id, file_hash):
                    yield f"data: {json.dumps({'type': 'skipped', 'filename': filename, 'reason': 'Already processed'})}\n\n"
                    await asyncio.sleep(0)  # Force flush
                    continue
                
                # Determine file type
                file_ext = Path(file_path).suffix.lower().lstrip('.')
                
                # Process file
                start_time = datetime.now()
                result = doc_processor.process_file(
                    file_path=file_path,
                    file_type=file_ext,
                    user_id=user_id
                )
                
                # Store document metadata with hash FIRST (before chunks)
                doc_query = """
                    INSERT INTO documents (
                        id, user_id, filename, file_type, file_hash,
                        detected_languages, file_size, upload_timestamp
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """
                db.execute_query(
                    doc_query,
                    (
                        str(result.document_id),
                        user_id,
                        filename,
                        result.metadata.file_type,
                        file_hash,
                        result.detected_languages,
                        result.metadata.file_size,
                        result.metadata.upload_timestamp
                    )
                )
                
                # Generate embeddings and store chunks
                for chunk in result.chunks:
                    embedding_result = embedding_generator.generate_embedding(
                        text=chunk.text_content,
                        chunk_id=str(chunk.id),
                        languages=chunk.languages,
                        user_id=chunk.user_id
                    )
                    
                    # Store chunk in database
                    query = """
                        INSERT INTO chunks (
                            id, document_id, user_id, chunk_index, text_content,
                            languages, char_start, char_end, embedding, created_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """
                    db.execute_query(
                        query,
                        (
                            str(chunk.id),
                            str(chunk.document_id),
                            chunk.user_id,
                            chunk.chunk_index,
                            chunk.text_content,
                            chunk.languages,
                            chunk.char_start,
                            chunk.char_end,
                            embedding_result.embedding.tolist(),
                            chunk.created_at
                        )
                    )
                
                processing_time = (datetime.now() - start_time).total_seconds()
                
                yield f"data: {json.dumps({'type': 'processed', 'filename': filename, 'processing_time': f'{processing_time:.2f}'})}\n\n"
                await asyncio.sleep(0)  # Force flush
                
            except UnsupportedFormatError as e:
                yield f"data: {json.dumps({'type': 'skipped', 'filename': filename, 'reason': f'Unsupported format: {e.file_type}'})}\n\n"
                await asyncio.sleep(0)  # Force flush
            except ProcessingError as e:
                yield f"data: {json.dumps({'type': 'failed', 'filename': filename, 'reason': str(e)})}\n\n"
                await asyncio.sleep(0)  # Force flush
            except Exception as e:
                logger.error(f"Unexpected error processing {filename}: {e}")
                yield f"data: {json.dumps({'type': 'failed', 'filename': filename, 'reason': f'Unexpected error: {str(e)}'})}\n\n"
                await asyncio.sleep(0)  # Force flush
        
        # Send complete event
        yield f"data: {json.dumps({'type': 'complete'})}\n\n"
        await asyncio.sleep(0)  # Force flush
        
    except ValueError as e:
        yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
        await asyncio.sleep(0)  # Force flush
    except Exception as e:
        logger.error(f"Batch processing error: {e}")
        yield f"data: {json.dumps({'type': 'error', 'message': f'Batch processing failed: {str(e)}'})}\n\n"
        await asyncio.sleep(0)  # Force flush


@router.post("/batch-process")
async def batch_process_directory(request: BatchProcessRequest):
    """
    Batch process all supported files in a directory.
    
    Streams progress updates as Server-Sent Events (SSE).
    Automatically skips files that have already been processed.
    
    Args:
        request: BatchProcessRequest with user_id and directory_path
        
    Returns:
        StreamingResponse with SSE progress updates
        
    Raises:
        HTTPException 400: If user_id is invalid or directory doesn't exist
    """
    try:
        # Validate user_id
        validate_user_id(request.user_id)
        
        # Validate directory exists
        if not os.path.exists(request.directory_path):
            raise HTTPException(
                status_code=400,
                detail=f"Directory does not exist: {request.directory_path}"
            )
        
        if not os.path.isdir(request.directory_path):
            raise HTTPException(
                status_code=400,
                detail=f"Path is not a directory: {request.directory_path}"
            )
        
        logger.info(
            f"Starting batch processing for user {request.user_id}, "
            f"directory: {request.directory_path}"
        )
        
        return StreamingResponse(
            process_directory_stream(request.user_id, request.directory_path),
            media_type="text/event-stream"
        )
        
    except InvalidUserError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Batch processing request failed: {type(e).__name__}: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {str(e)}")
