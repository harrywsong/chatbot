"""
Embedding Generator Service for Processing Server ONLY

This module generates vector embeddings for text chunks using Ollama with
multilingual model support. It runs ONLY on the Processing Server with RTX 4080 GPU,
never on the Raspberry Pi.
"""

import os
import time
import logging
from typing import List, Optional
from dataclasses import dataclass
import numpy as np
import httpx

from models.user import validate_user_id, InvalidUserError

logger = logging.getLogger(__name__)


class EmbeddingError(Exception):
    """Raised when embedding generation fails after retries."""
    pass


class OllamaError(Exception):
    """Raised when Ollama service encounters an error."""
    pass


class EnvironmentError(Exception):
    """Raised when component is run on wrong environment."""
    
    def __init__(self):
        super().__init__(
            "EmbeddingGenerator can ONLY run on Processing Server. "
            "Set PROCESSING_SERVER=true environment variable."
        )


@dataclass
class EmbeddingResult:
    """Result of embedding generation."""
    embedding: np.ndarray
    chunk_id: str
    user_id: int
    languages: List[str]
    model_name: str
    generation_time: float


class OllamaClient:
    """
    Client wrapper for Ollama embedding service.
    
    Handles communication with Ollama API for embedding generation.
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
            
            # Check for NaN or Inf values
            if np.isnan(embedding).any():
                raise OllamaError("Embedding contains NaN values")
            if np.isinf(embedding).any():
                raise OllamaError("Embedding contains Inf values")
            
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


class EmbeddingGenerator:
    """
    Generates vector embeddings for text chunks with multilingual support.
    
    CRITICAL: This component runs ONLY on the Processing Server (RTX 4080 PC).
    It must NEVER run on the Raspberry Pi.
    
    Features:
    - Ollama integration for multilingual embedding models
    - Retry logic with exponential backoff (max 3 retries)
    - User ID tracking for all embeddings
    - Batch processing for efficiency
    - Language metadata association
    """
    
    def __init__(
        self,
        ollama_client: Optional[OllamaClient] = None,
        model_name: str = "nomic-embed-text",
        max_retries: int = 3
    ):
        """
        Initialize EmbeddingGenerator.
        
        Args:
            ollama_client: OllamaClient instance (creates default if None)
            model_name: Name of multilingual embedding model
            max_retries: Maximum number of retry attempts (default: 3)
            
        Raises:
            EnvironmentError: If not running on Processing Server
        """
        # Runtime check: ensure running on Processing Server
        if not self._is_processing_server():
            raise EnvironmentError()
        
        self.ollama_client = ollama_client or OllamaClient()
        self.model_name = model_name
        self.max_retries = max_retries
        
        logger.info(
            f"EmbeddingGenerator initialized on Processing Server "
            f"with model={model_name}, max_retries={max_retries}"
        )
    
    def _is_processing_server(self) -> bool:
        """
        Check if running on Processing Server.
        
        Returns:
            True if PROCESSING_SERVER environment variable is set to 'true'
        """
        return os.getenv('PROCESSING_SERVER', '').lower() == 'true'
    
    def generate_embedding(
        self,
        text: str,
        chunk_id: str,
        languages: List[str],
        user_id: int
    ) -> EmbeddingResult:
        """
        Generate embedding vector for text with retry logic.
        
        Args:
            text: Text content to embed
            chunk_id: Unique identifier for the chunk
            languages: Detected languages in the text
            user_id: ID of the user who owns this chunk (1, 2, or 3)
            
        Returns:
            EmbeddingResult with embedding vector and metadata
            
        Raises:
            EmbeddingError: If generation fails after max retries
            InvalidUserError: If user_id is not 1, 2, or 3
        """
        # Validate user_id
        validate_user_id(user_id)
        
        # Validate text content
        if not text or not text.strip():
            raise EmbeddingError("Cannot generate embedding for empty text")
        
        # Truncate very long text (bge-m3 has 8192 token limit)
        if len(text) > 30000:  # Roughly 8k tokens
            logger.warning(f"Text too long ({len(text)} chars), truncating to 30000 chars")
            text = text[:30000]
        
        start_time = time.time()
        
        for attempt in range(self.max_retries):
            try:
                embedding = self.ollama_client.embed(text, self.model_name)
                
                generation_time = time.time() - start_time
                
                logger.info(
                    f"Generated embedding for chunk {chunk_id}, user {user_id}, "
                    f"languages={languages}, dim={len(embedding)}, "
                    f"time={generation_time:.3f}s"
                )
                
                return EmbeddingResult(
                    embedding=embedding,
                    chunk_id=chunk_id,
                    user_id=user_id,
                    languages=languages,
                    model_name=self.model_name,
                    generation_time=generation_time
                )
                
            except OllamaError as e:
                if attempt == self.max_retries - 1:
                    # Final attempt failed
                    logger.error(
                        f"Embedding generation failed after {self.max_retries} attempts "
                        f"for chunk {chunk_id}, user {user_id}: {e}"
                    )
                    raise EmbeddingError(
                        f"Failed to generate embedding after {self.max_retries} attempts: {e}"
                    )
                
                # Calculate exponential backoff wait time
                wait_time = 2 ** attempt
                logger.warning(
                    f"Embedding attempt {attempt + 1}/{self.max_retries} failed "
                    f"for chunk {chunk_id}, user {user_id}. "
                    f"Retrying in {wait_time}s. Error: {e}"
                )
                time.sleep(wait_time)
        
        # Should never reach here, but just in case
        raise EmbeddingError("Unexpected error in retry logic")
    
    def generate_batch(
        self,
        texts: List[str],
        chunk_ids: List[str],
        languages_list: List[List[str]],
        user_ids: List[int]
    ) -> List[EmbeddingResult]:
        """
        Generate embeddings for multiple texts efficiently.
        
        Processes texts sequentially with retry logic for each.
        
        Args:
            texts: List of text contents to embed
            chunk_ids: List of chunk identifiers
            languages_list: List of language lists for each text
            user_ids: List of user IDs corresponding to each text
            
        Returns:
            List of EmbeddingResult objects
            
        Raises:
            ValueError: If input lists have different lengths
            InvalidUserError: If any user_id is not 1, 2, or 3
        """
        # Validate input lengths
        if not (len(texts) == len(chunk_ids) == len(languages_list) == len(user_ids)):
            raise ValueError(
                f"Input lists must have same length: "
                f"texts={len(texts)}, chunk_ids={len(chunk_ids)}, "
                f"languages_list={len(languages_list)}, user_ids={len(user_ids)}"
            )
        
        # Validate all user_ids
        for user_id in user_ids:
            validate_user_id(user_id)
        
        results = []
        
        logger.info(f"Starting batch embedding generation for {len(texts)} texts")
        
        for i, (text, chunk_id, languages, user_id) in enumerate(
            zip(texts, chunk_ids, languages_list, user_ids)
        ):
            try:
                result = self.generate_embedding(text, chunk_id, languages, user_id)
                results.append(result)
                
                if (i + 1) % 10 == 0:
                    logger.info(f"Batch progress: {i + 1}/{len(texts)} embeddings generated")
                    
            except EmbeddingError as e:
                logger.error(
                    f"Failed to generate embedding for chunk {chunk_id} "
                    f"in batch (index {i}): {e}"
                )
                # Continue with remaining texts instead of failing entire batch
                # Caller can check if results length matches input length
                continue
        
        logger.info(
            f"Batch embedding generation complete: "
            f"{len(results)}/{len(texts)} successful"
        )
        
        return results
    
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
