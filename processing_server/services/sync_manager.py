"""SyncManager: HTTP-based data synchronization from Processing Server to Raspberry Pi.

Replaces the old SSH/psql approach with a single JSON POST to the Pi's
/sync/ingest endpoint. This is faster, simpler, and does not require SSH
key configuration.
"""
import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import httpx

from database.connection import DatabaseConnection

logger = logging.getLogger(__name__)


@dataclass
class SyncResult:
    """Result of data synchronization."""
    success: bool
    documents_synced: int
    chunks_synced: int
    duration: float
    errors: list[str]


class SyncManager:
    """Synchronize processed data from Processing Server to Raspberry Pi via HTTP.

    POSTs all document and chunk data (including embeddings) as a single JSON
    payload to the Pi's /sync/ingest endpoint. The Pi handles bulk upsert.

    This component runs ONLY on the Processing Server.
    """

    def __init__(
        self,
        source_db: DatabaseConnection,
        pi_api_url: str,
        max_retries: int = 3,
        timeout: float = 120.0
    ):
        """
        Args:
            source_db: Source database connection on Processing Server
            pi_api_url: Base URL of Raspberry Pi API (e.g. http://192.168.1.139:9001)
            max_retries: Maximum retry attempts for failed requests
            timeout: HTTP request timeout in seconds
        """
        self.source_db = source_db
        self.pi_api_url = pi_api_url.rstrip('/')
        self.max_retries = max_retries
        self.timeout = timeout

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def sync_full(self) -> SyncResult:
        """Sync ALL documents and chunks to the Raspberry Pi."""
        return self._sync(since=None)

    def sync_incremental(self, since: datetime) -> SyncResult:
        """Sync only documents uploaded after *since*."""
        return self._sync(since=since)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _sync(self, since: Optional[datetime]) -> SyncResult:
        start_time = time.time()
        errors: list[str] = []

        label = "full" if since is None else f"incremental since {since}"
        logger.info(f"Starting {label} synchronization")

        # 1. Fetch documents from source DB
        if since is None:
            documents = self.source_db.execute_query(
                "SELECT id, user_id, filename, file_type, upload_timestamp, "
                "detected_languages, metadata FROM documents ORDER BY upload_timestamp"
            )
        else:
            documents = self.source_db.execute_query(
                "SELECT id, user_id, filename, file_type, upload_timestamp, "
                "detected_languages, metadata FROM documents "
                "WHERE upload_timestamp > %s ORDER BY upload_timestamp",
                (since,)
            )

        if not documents:
            logger.info("No documents to sync")
            return SyncResult(
                success=True,
                documents_synced=0,
                chunks_synced=0,
                duration=time.time() - start_time,
                errors=[]
            )

        logger.info(f"Fetched {len(documents)} documents to sync")

        # 2. For each document, fetch its chunks (with embeddings)
        doc_ids = [str(doc['id']) for doc in documents]
        placeholders = ','.join(['%s'] * len(doc_ids))
        chunks = self.source_db.execute_query(
            f"SELECT id, document_id, user_id, chunk_index, text_content, "
            f"languages, embedding, created_at, metadata "
            f"FROM chunks WHERE document_id IN ({placeholders}) ORDER BY chunk_index",
            tuple(doc_ids)
        )

        logger.info(f"Fetched {len(chunks)} chunks")

        # 3. Serialize to JSON payload
        payload = self._build_payload(documents, chunks)

        # 4. POST to Pi
        try:
            result = self._post_with_retry(payload)
            documents_synced = result.get('documents_upserted', len(documents))
            chunks_synced = result.get('chunks_upserted', len(chunks))
        except Exception as e:
            error_msg = f"HTTP sync failed: {e}"
            logger.error(error_msg)
            errors.append(error_msg)
            return SyncResult(
                success=False,
                documents_synced=0,
                chunks_synced=0,
                duration=time.time() - start_time,
                errors=errors
            )

        duration = time.time() - start_time
        logger.info(
            f"Sync complete: {documents_synced} documents, "
            f"{chunks_synced} chunks in {duration:.2f}s"
        )

        return SyncResult(
            success=True,
            documents_synced=documents_synced,
            chunks_synced=chunks_synced,
            duration=duration,
            errors=errors
        )

    def _build_payload(self, documents: list, chunks: list) -> dict:
        """Serialize documents and chunks to a JSON-safe dict."""
        docs_out = []
        for doc in documents:
            docs_out.append({
                'id': str(doc['id']),
                'user_id': doc['user_id'],
                'filename': doc['filename'],
                'file_type': doc['file_type'],
                'upload_timestamp': doc['upload_timestamp'].isoformat()
                    if hasattr(doc['upload_timestamp'], 'isoformat') else str(doc['upload_timestamp']),
                'detected_languages': list(doc['detected_languages'] or []),
                'metadata': doc['metadata'] if isinstance(doc['metadata'], dict) else {},
            })

        chunks_out = []
        for chunk in chunks:
            # embedding may be stored as a pgvector type or a Python list
            embedding = chunk['embedding']
            if hasattr(embedding, 'tolist'):
                embedding = embedding.tolist()
            elif isinstance(embedding, str):
                # pgvector returns '[0.1,0.2,...]' strings in some drivers
                embedding = json.loads(embedding.replace('(', '[').replace(')', ']'))

            chunks_out.append({
                'id': str(chunk['id']),
                'document_id': str(chunk['document_id']),
                'user_id': chunk['user_id'],
                'chunk_index': chunk['chunk_index'],
                'text_content': chunk['text_content'],
                'languages': list(chunk['languages'] or []),
                'embedding': embedding,
                'created_at': chunk['created_at'].isoformat()
                    if hasattr(chunk['created_at'], 'isoformat') else str(chunk['created_at']),
                'metadata': chunk['metadata'] if isinstance(chunk['metadata'], dict) else {},
            })

        return {'documents': docs_out, 'chunks': chunks_out}

    def _post_with_retry(self, payload: dict) -> dict:
        """POST payload to Pi's /sync/ingest with retry logic."""
        url = f"{self.pi_api_url}/sync/ingest"
        last_error: Optional[Exception] = None

        for attempt in range(self.max_retries):
            try:
                logger.info(
                    f"Posting sync payload to {url} "
                    f"(attempt {attempt + 1}/{self.max_retries})"
                )
                response = httpx.post(
                    url,
                    json=payload,
                    timeout=self.timeout
                )
                response.raise_for_status()
                return response.json()
            except Exception as e:
                last_error = e
                logger.warning(f"Sync POST attempt {attempt + 1} failed: {e}")
                if attempt < self.max_retries - 1:
                    wait = 2 ** attempt
                    logger.info(f"Retrying in {wait}s...")
                    time.sleep(wait)

        raise RuntimeError(
            f"Failed to POST sync data after {self.max_retries} attempts: {last_error}"
        )

    def verify_integrity(self) -> bool:
        """Verify document/chunk counts match by calling the Pi's health/stats endpoint."""
        try:
            source_docs = self.source_db.execute_query("SELECT COUNT(*) as n FROM documents")
            source_chunks = self.source_db.execute_query("SELECT COUNT(*) as n FROM chunks")
            source_doc_count = source_docs[0]['n'] if source_docs else 0
            source_chunk_count = source_chunks[0]['n'] if source_chunks else 0

            response = httpx.get(
                f"{self.pi_api_url}/sync/stats",
                timeout=10.0
            )
            response.raise_for_status()
            stats = response.json()

            pi_doc_count = stats.get('document_count', -1)
            pi_chunk_count = stats.get('chunk_count', -1)

            if source_doc_count != pi_doc_count:
                logger.error(
                    f"Document count mismatch: source={source_doc_count}, pi={pi_doc_count}"
                )
                return False

            if source_chunk_count != pi_chunk_count:
                logger.error(
                    f"Chunk count mismatch: source={source_chunk_count}, pi={pi_chunk_count}"
                )
                return False

            logger.info(
                f"Integrity check passed: {source_doc_count} documents, "
                f"{source_chunk_count} chunks"
            )
            return True

        except Exception as e:
            logger.error(f"Integrity verification failed: {e}")
            return False
