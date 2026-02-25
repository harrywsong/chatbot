"""Enhanced ChunkStore with hybrid search capabilities."""
import logging
from typing import List, Optional
from uuid import UUID
import numpy as np
from datetime import datetime

from database.connection import DatabaseConnection
from models.document import DocumentMetadata, Chunk, ChunkResult
from models.user import validate_user_id

logger = logging.getLogger(__name__)


class ChunkStore:
    """Store and retrieve document chunks with vector embeddings and hybrid search."""

    def __init__(self, db_connection: DatabaseConnection):
        self.db = db_connection

    def hybrid_search(
        self,
        query_embedding: np.ndarray,
        user_id: int,
        top_k: int = 20,
        keywords: Optional[List[str]] = None,
        months: Optional[List[int]] = None,
        years: Optional[List[int]] = None,
        language_filter: Optional[List[str]] = None
    ) -> List[ChunkResult]:
        """
        Perform hybrid search combining keyword filtering and vector similarity.
        
        Strategy:
        1. Filter by keywords (text search on chunk content)
        2. Filter by date range (if months/years provided)
        3. Apply vector similarity ranking
        4. Return top_k results
        
        Args:
            query_embedding: Query vector for similarity search
            user_id: ID of the user performing the search
            top_k: Number of results to return
            keywords: List of keywords to filter by (case-insensitive)
            months: List of month numbers (1-12) to filter by
            years: List of years to filter by
            language_filter: Optional list of language codes
            
        Returns:
            List of ChunkResult ordered by similarity score
        """
        validate_user_id(user_id)

        embedding_list = query_embedding.tolist() if isinstance(query_embedding, np.ndarray) else query_embedding

        # Build WHERE clause conditions
        where_conditions = ["c.user_id = %s"]
        params = [embedding_list, user_id]

        # Add keyword filtering (case-insensitive text search)
        if keywords:
            keyword_conditions = []
            for keyword in keywords:
                keyword_conditions.append("LOWER(c.text_content) LIKE %s")
                params.append(f"%{keyword.lower()}%")
            where_conditions.append(f"({' OR '.join(keyword_conditions)})")
            logger.info(f"Applying keyword filter: {keywords}")

        # Add date filtering
        if months or years:
            date_conditions = []
            if months:
                # Extract month from document upload_timestamp
                month_placeholders = ','.join(['%s'] * len(months))
                date_conditions.append(f"EXTRACT(MONTH FROM d.upload_timestamp) IN ({month_placeholders})")
                params.extend(months)
                logger.info(f"Applying month filter: {months}")
            
            if years:
                year_placeholders = ','.join(['%s'] * len(years))
                date_conditions.append(f"EXTRACT(YEAR FROM d.upload_timestamp) IN ({year_placeholders})")
                params.extend(years)
                logger.info(f"Applying year filter: {years}")
            
            if date_conditions:
                where_conditions.append(f"({' AND '.join(date_conditions)})")

        # Add language filter
        if language_filter:
            where_conditions.append("c.languages && %s")
            params.append(language_filter)

        # Build final query
        where_clause = " AND ".join(where_conditions)
        
        query = f"""
            SELECT
                c.id, c.document_id, c.user_id, c.chunk_index, c.text_content,
                c.languages, c.created_at, c.metadata,
                d.filename, d.file_type, d.upload_timestamp, d.detected_languages,
                1 - (c.embedding <=> %s::vector) AS similarity_score
            FROM chunks c
            LEFT JOIN documents d ON c.document_id = d.id
            WHERE {where_clause}
            ORDER BY c.embedding <=> %s::vector
            LIMIT %s
        """
        
        # Add embedding for ORDER BY and LIMIT
        params.extend([embedding_list, top_k])

        logger.debug(f"Hybrid search query: {query}")
        logger.debug(f"Params count: {len(params)}")

        results = self.db.execute_query(query, tuple(params))

        if not results:
            logger.info(f"No chunks found for user {user_id} with hybrid search")
            return []

        # Convert results to ChunkResult objects
        chunk_results = []
        for row in results:
            chunk = Chunk(
                id=UUID(row['id']),
                document_id=UUID(row['document_id']),
                user_id=row['user_id'],
                chunk_index=row['chunk_index'],
                text_content=row['text_content'],
                languages=row['languages'],
                created_at=row['created_at'],
                metadata=row['metadata']
            )

            doc_metadata = None
            if row['filename']:
                doc_metadata = DocumentMetadata(
                    id=UUID(row['document_id']),
                    user_id=row['user_id'],
                    filename=row['filename'],
                    file_type=row['file_type'],
                    upload_timestamp=row['upload_timestamp'],
                    detected_languages=row['detected_languages']
                )

            chunk_result = ChunkResult(
                chunk=chunk,
                similarity_score=float(row['similarity_score']),
                document_metadata=doc_metadata
            )
            chunk_results.append(chunk_result)

        logger.info(f"Hybrid search found {len(chunk_results)} chunks for user {user_id}")
        return chunk_results

    # Keep all existing methods from original chunk_store.py
    # (store_document, store_chunks, similarity_search, get_chunks_by_user)
