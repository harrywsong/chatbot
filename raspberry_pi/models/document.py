"""Document and Chunk models for the chatbot system."""
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional
from uuid import UUID
import numpy as np


@dataclass
class DocumentMetadata:
    """Metadata for uploaded documents."""
    id: UUID
    user_id: int
    filename: str
    file_type: str  # 'pdf', 'image', 'text'
    upload_timestamp: datetime
    detected_languages: List[str]  # ['ko', 'en', 'zh', etc.]
    metadata: Optional[dict] = None


@dataclass
class Chunk:
    """Text chunk with metadata."""
    id: UUID
    document_id: UUID
    user_id: int
    chunk_index: int
    text_content: str
    languages: List[str]
    created_at: datetime
    metadata: Optional[dict] = None


@dataclass
class ChunkResult:
    """Chunk retrieved from similarity search."""
    chunk: Chunk
    similarity_score: float
    document_metadata: Optional[DocumentMetadata] = None


@dataclass
class RetrievalResult:
    """Result of context retrieval for RAG."""
    chunks: List[ChunkResult]
    query_embedding: np.ndarray
    retrieval_time: float
    user_id: int
