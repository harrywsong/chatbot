"""
RAG Engine for Retrieval Augmented Generation with User Isolation

This module provides the RAGEngine class that retrieves relevant document chunks
and coordinates response generation with strict user isolation.
"""

import time
import logging
from typing import List, Optional
import numpy as np
import httpx

from database.chunk_store import ChunkStore
from models.document import RetrievalResult, ChunkResult
from models.user import validate_user_id, InvalidUserError

logger = logging.getLogger(__name__)


class OllamaError(Exception):
    """Raised when Ollama service encounters an error."""
    pass


class OllamaClient:
    """
    Client wrapper for Ollama embedding service on Raspberry Pi.
    
    Handles communication with Ollama API for embedding generation during queries.
    """
    
    def __init__(self, base_url: str = "http://localhost:11434", timeout: float = 30.0):
        """
        Initialize Ollama client.
        
        Args:
            base_url: Base URL for Ollama service (default: http://localhost:11434)
            timeout: Request timeout in seconds (default: 30.0)
        """
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.client = httpx.Client(timeout=timeout)
        logger.info(f"OllamaClient initialized with base_url={base_url}")
    
    def embed(self, text: str, model: str) -> np.ndarray:
        """
        Generate embedding for text using specified model.
        
        Args:
            text: Text content to embed
            model: Name of the embedding model
            
        Returns:
            Numpy array containing embedding vector
            
        Raises:
            OllamaError: If embedding generation fails
        """
        try:
            response = self.client.post(
                f"{self.base_url}/api/embeddings",
                json={
                    "model": model,
                    "prompt": text
                }
            )
            
            if response.status_code != 200:
                raise OllamaError(
                    f"Ollama API returned status {response.status_code}: {response.text}"
                )
            
            data = response.json()
            
            if "embedding" not in data:
                raise OllamaError(f"No embedding in response: {data}")
            
            embedding = np.array(data["embedding"], dtype=np.float32)
            
            return embedding
            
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


class RAGEngine:
    """
    Retrieval Augmented Generation engine with strict user isolation.
    
    This component runs on the Raspberry Pi and performs:
    - Query embedding generation via Ollama
    - Similarity search in ChunkStore filtered by user_id
    - Cross-lingual retrieval (Korean ↔ English)
    - Ranking by relevance score
    
    CRITICAL: All operations enforce strict user isolation. Users can ONLY
    retrieve chunks from their own documents.
    """
    
    def __init__(
        self,
        chunk_store: ChunkStore,
        ollama_client: Optional[OllamaClient] = None,
        embedding_model: str = "nomic-embed-text"
    ):
        """
        Initialize RAG Engine.
        
        Args:
            chunk_store: ChunkStore instance for database operations
            ollama_client: OllamaClient instance (creates default if None)
            embedding_model: Name of multilingual embedding model
        """
        self.chunk_store = chunk_store
        self.ollama_client = ollama_client or OllamaClient()
        self.embedding_model = embedding_model
        
        logger.info(
            f"RAGEngine initialized with embedding_model={embedding_model}"
        )
    
    def retrieve_context(
        self,
        query: str,
        user_id: int,
        top_k: int = 5,
        language_filter: Optional[List[str]] = None
    ) -> RetrievalResult:
        """
        Retrieve relevant chunks for a query filtered by user.
        
        This method:
        1. Validates user_id (must be 1, 2, or 3)
        2. Generates query embedding via Ollama
        3. Performs similarity search in ChunkStore filtered by user_id
        4. Returns top K chunks with metadata and scores
        5. Enforces strict user isolation - NEVER returns other users' chunks
        
        Args:
            query: User query text
            user_id: ID of the user performing the query (1, 2, or 3)
            top_k: Number of chunks to retrieve (default: 5)
            language_filter: Optional list of language codes to filter by
            
        Returns:
            RetrievalResult with chunks, scores, metadata, and query embedding
            Only returns chunks belonging to the specified user_id
            
        Raises:
            InvalidUserError: If user_id is not 1, 2, or 3
            OllamaError: If embedding generation fails
        """
        # Validate user_id
        validate_user_id(user_id)
        
        start_time = time.time()
        
        logger.info(
            f"Retrieving context for user {user_id}, query length={len(query)}, "
            f"top_k={top_k}, language_filter={language_filter}"
        )
        
        # Generate query embedding
        try:
            query_embedding = self.ollama_client.embed(query, self.embedding_model)
            logger.debug(
                f"Generated query embedding for user {user_id}, "
                f"dimension={len(query_embedding)}"
            )
        except OllamaError as e:
            logger.error(f"Failed to generate query embedding for user {user_id}: {e}")
            raise
        
        # Perform similarity search filtered by user_id
        # ChunkStore enforces user isolation - only returns user's chunks
        chunks = self.chunk_store.similarity_search(
            query_embedding=query_embedding,
            user_id=user_id,
            top_k=top_k,
            language_filter=language_filter
        )
        
        retrieval_time = time.time() - start_time
        
        logger.info(
            f"Retrieved {len(chunks)} chunks for user {user_id} "
            f"in {retrieval_time:.3f}s"
        )
        
        # Log chunk details for debugging
        if chunks:
            for i, chunk_result in enumerate(chunks):
                logger.debug(
                    f"Chunk {i+1}: score={chunk_result.similarity_score:.4f}, "
                    f"languages={chunk_result.chunk.languages}, "
                    f"length={len(chunk_result.chunk.text_content)}"
                )
        
        return RetrievalResult(
            chunks=chunks,
            query_embedding=query_embedding,
            retrieval_time=retrieval_time,
            user_id=user_id
        )
    
    def check_service_health(self) -> bool:
        """
        Check if Ollama service is available.
        
        Returns:
            True if service is healthy, False otherwise
        """
        return self.ollama_client.health_check()
    
    def close(self):
        """Close the Ollama client connection."""
        self.ollama_client.close()
