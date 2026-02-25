"""
Improved RAG Engine with Hybrid Search (Keyword + Vector Similarity)

This module provides enhanced retrieval with:
- Keyword filtering before vector search
- Increased top_k for better coverage
- Date range filtering
- Document-level aggregation
"""

import time
import logging
import re
from typing import List, Optional, Dict, Any
from datetime import datetime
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
    """Client wrapper for Ollama embedding service on Raspberry Pi."""

    def __init__(self, base_url: str = "http://localhost:11434", timeout: float = 30.0):
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.client = httpx.Client(timeout=timeout)
        logger.info(f"OllamaClient initialized with base_url={base_url}")

    def embed(self, text: str, model: str) -> np.ndarray:
        try:
            response = self.client.post(
                f"{self.base_url}/api/embeddings",
                json={"model": model, "prompt": text}
            )

            if response.status_code != 200:
                raise OllamaError(
                    f"Ollama API returned status {response.status_code}: {response.text}"
                )

            data = response.json()
            if "embedding" not in data:
                raise OllamaError(f"No embedding in response: {data}")

            return np.array(data["embedding"], dtype=np.float32)

        except httpx.TimeoutException as e:
            raise OllamaError(f"Request timeout: {e}")
        except httpx.RequestError as e:
            raise OllamaError(f"Request failed: {e}")
        except Exception as e:
            raise OllamaError(f"Unexpected error: {e}")

    def health_check(self) -> bool:
        try:
            response = self.client.get(f"{self.base_url}/api/tags", timeout=5.0)
            return response.status_code == 200
        except Exception:
            return False

    def close(self):
        self.client.close()


class QueryAnalyzer:
    """Analyzes queries to extract keywords and filters."""
    
    # Common store names (English and Korean)
    STORES = [
        'costco', '코스트코',
        'hmart', 'h mart', 'h마트', '에이치마트',
        'no frills', 'nofrills', '노프릴스',
        'walmart', '월마트',
        'loblaws', '로블로스'
    ]
    
    # Month names (English and Korean)
    MONTHS = {
        'january': 1, 'february': 2, 'march': 3, 'april': 4,
        'may': 5, 'june': 6, 'july': 7, 'august': 8,
        'september': 9, 'october': 10, 'november': 11, 'december': 12,
        'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'jun': 6,
        'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12,
        # Korean months
        '1월': 1, '2월': 2, '3월': 3, '4월': 4, '5월': 5, '6월': 6,
        '7월': 7, '8월': 8, '9월': 9, '10월': 10, '11월': 11, '12월': 12
    }
    
    # Store name mappings (Korean -> English for keyword search)
    STORE_MAPPINGS = {
        '코스트코': 'costco',
        'h마트': 'hmart',
        '에이치마트': 'hmart',
        '노프릴스': 'no frills',
        '월마트': 'walmart',
        '로블로스': 'loblaws'
    }
    
    def analyze(self, query: str) -> Dict[str, Any]:
        """
        Extract structured information from query.
        
        Returns:
            Dict with keys: keywords, stores, months, years, date_range
        """
        query_lower = query.lower()
        
        # Extract store names
        stores = []
        keywords = []
        for store in self.STORES:
            if store in query_lower:
                stores.append(store)
                # Map Korean store names to English for keyword search
                if store in self.STORE_MAPPINGS:
                    keywords.append(self.STORE_MAPPINGS[store])
                else:
                    keywords.append(store)
        
        # Remove duplicates from keywords
        keywords = list(set(keywords))
        
        # Extract months
        months = []
        for month_name, month_num in self.MONTHS.items():
            if month_name in query_lower:
                months.append(month_num)
        
        # Extract years (2020-2030)
        years = re.findall(r'\b(202[0-9])\b', query)
        years = [int(y) for y in years]
        
        # Add spending/cost related keywords (Korean and English)
        spending_keywords = ['spend', 'spent', 'cost', 'total', 'price', 'paid', '썼', '쓴', '지출', '총']
        if any(word in query_lower for word in spending_keywords):
            if 'total' not in keywords:
                keywords.append('total')
        
        return {
            'keywords': keywords,
            'stores': stores,
            'months': months,
            'years': years,
            'has_aggregation': any(word in query_lower for word in ['total', 'sum', 'all', 'entire', '총', '전체', '모두'])
        }


class RAGEngine:
    """
    Enhanced RAG Engine with hybrid search capabilities.
    
    Combines keyword filtering with vector similarity for better retrieval.
    """

    def __init__(
        self,
        chunk_store: ChunkStore,
        ollama_client: Optional[OllamaClient] = None,
        embedding_model: str = "bge-m3"
    ):
        self.chunk_store = chunk_store
        self.ollama_client = ollama_client or OllamaClient()
        self.embedding_model = embedding_model
        self.query_analyzer = QueryAnalyzer()

        logger.info(f"Enhanced RAGEngine initialized with embedding_model={embedding_model}")

    def retrieve_context(
        self,
        query: str,
        user_id: int,
        top_k: int = 5,
        language_filter: Optional[List[str]] = None
    ) -> RetrievalResult:
        """
        Retrieve relevant chunks using hybrid search.
        
        Strategy:
        1. Analyze query for keywords, stores, dates
        2. If keywords found, do keyword filtering first
        3. Then apply vector similarity search
        4. Increase top_k for aggregation queries
        """
        validate_user_id(user_id)
        start_time = time.time()

        # Analyze query
        analysis = self.query_analyzer.analyze(query)
        logger.info(f"Query analysis for user {user_id}: {analysis}")

        # Adjust top_k for aggregation queries
        effective_top_k = top_k
        if analysis['has_aggregation']:
            effective_top_k = max(top_k, 20)  # Get more chunks for aggregation
            logger.info(f"Aggregation query detected, increasing top_k to {effective_top_k}")

        # Generate query embedding
        try:
            query_embedding = self.ollama_client.embed(query, self.embedding_model)
            logger.debug(f"Generated query embedding, dimension={len(query_embedding)}")
        except OllamaError as e:
            logger.error(f"Failed to generate query embedding: {e}")
            raise

        # Perform hybrid search
        chunks = self._hybrid_search(
            query_embedding=query_embedding,
            user_id=user_id,
            top_k=effective_top_k,
            keywords=analysis['keywords'],
            months=analysis['months'],
            years=analysis['years'],
            language_filter=language_filter
        )

        retrieval_time = time.time() - start_time

        logger.info(f"Retrieved {len(chunks)} chunks for user {user_id} in {retrieval_time:.3f}s")

        # Log chunk details
        for i, chunk_result in enumerate(chunks[:5]):  # Log first 5
            logger.debug(
                f"Chunk {i+1}: score={chunk_result.similarity_score:.4f}, "
                f"doc={chunk_result.document_metadata.filename if chunk_result.document_metadata else 'unknown'}, "
                f"length={len(chunk_result.chunk.text_content)}"
            )

        return RetrievalResult(
            chunks=chunks,
            query_embedding=query_embedding,
            retrieval_time=retrieval_time,
            user_id=user_id
        )

    def _hybrid_search(
        self,
        query_embedding: np.ndarray,
        user_id: int,
        top_k: int,
        keywords: List[str],
        months: List[int],
        years: List[int],
        language_filter: Optional[List[str]] = None
    ) -> List[ChunkResult]:
        """
        Use pure vector similarity for best cross-lingual matching.
        
        The multilingual embedding model (bge-m3) handles semantic matching
        across languages, so we don't need keyword or date filtering.
        The LLM will filter results based on the actual query intent.
        """
        return self.chunk_store.similarity_search(
            query_embedding=query_embedding,
            user_id=user_id,
            top_k=top_k,
            language_filter=language_filter
        )

    def check_service_health(self) -> bool:
        return self.ollama_client.health_check()

    def close(self):
        self.ollama_client.close()
