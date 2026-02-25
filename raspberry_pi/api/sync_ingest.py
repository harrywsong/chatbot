"""Bulk sync ingest endpoint — receives processed data from the Processing Server.

The Processing Server POSTs a JSON payload containing all documents and chunks
(with pre-computed embeddings). This endpoint upserts everything into the Pi's
local PostgreSQL/pgvector database.

Also exposes GET /sync/stats so the Processing Server can verify integrity.
"""
import json
import logging
from datetime import datetime
from typing import Annotated, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from database.connection import get_db_connection

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/sync")


# ---------------------------------------------------------------------------
# Pydantic models for the ingest payload
# ---------------------------------------------------------------------------

class DocumentPayload(BaseModel):
    id: str
    user_id: int
    filename: str
    file_type: str
    upload_timestamp: str
    detected_languages: List[str]
    metadata: dict = {}


class ChunkPayload(BaseModel):
    id: str
    document_id: str
    user_id: int
    chunk_index: int
    text_content: str
    languages: List[str]
    embedding: List[float]      # 1024-dim vector
    created_at: str
    metadata: dict = {}


class IngestPayload(BaseModel):
    documents: List[DocumentPayload]
    chunks: List[ChunkPayload]


class IngestResponse(BaseModel):
    documents_upserted: int
    chunks_upserted: int
    duration_ms: float


class StatsResponse(BaseModel):
    document_count: int
    chunk_count: int


class ClearResponse(BaseModel):
    documents_deleted: int
    chunks_deleted: int


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/ingest", response_model=IngestResponse)
async def ingest_sync_data(payload: IngestPayload):
    """
    Receive bulk document and chunk data from the Processing Server and upsert
    into the local database.  Embeddings are stored directly as pgvector vectors.
    """
    start = datetime.now()
    db = get_db_connection()

    try:
        # --- Upsert documents ---
        doc_query = """
            INSERT INTO documents
                (id, user_id, filename, file_type, upload_timestamp,
                 detected_languages, metadata)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
                user_id            = EXCLUDED.user_id,
                filename           = EXCLUDED.filename,
                file_type          = EXCLUDED.file_type,
                upload_timestamp   = EXCLUDED.upload_timestamp,
                detected_languages = EXCLUDED.detected_languages,
                metadata           = EXCLUDED.metadata
        """
        doc_params = []
        for doc in payload.documents:
            doc_params.append((
                doc.id,
                doc.user_id,
                doc.filename,
                doc.file_type,
                doc.upload_timestamp,
                doc.detected_languages,
                json.dumps(doc.metadata),
            ))

        if doc_params:
            db.execute_many(doc_query, doc_params)
        logger.info(f"Upserted {len(doc_params)} documents")

        # --- Upsert chunks ---
        chunk_query = """
            INSERT INTO chunks
                (id, document_id, user_id, chunk_index, text_content,
                 languages, embedding, created_at, metadata)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
                document_id  = EXCLUDED.document_id,
                user_id      = EXCLUDED.user_id,
                chunk_index  = EXCLUDED.chunk_index,
                text_content = EXCLUDED.text_content,
                languages    = EXCLUDED.languages,
                embedding    = EXCLUDED.embedding,
                created_at   = EXCLUDED.created_at,
                metadata     = EXCLUDED.metadata
        """
        chunk_params = []
        for chunk in payload.chunks:
            # pgvector expects the vector as a Python list; psycopg2 with
            # pgvector registered will handle list → vector cast.
            chunk_params.append((
                chunk.id,
                chunk.document_id,
                chunk.user_id,
                chunk.chunk_index,
                chunk.text_content,
                chunk.languages,
                chunk.embedding,
                chunk.created_at,
                json.dumps(chunk.metadata),
            ))

        if chunk_params:
            db.execute_many(chunk_query, chunk_params)
        logger.info(f"Upserted {len(chunk_params)} chunks")

        duration_ms = (datetime.now() - start).total_seconds() * 1000

        return IngestResponse(
            documents_upserted=len(doc_params),
            chunks_upserted=len(chunk_params),
            duration_ms=round(duration_ms, 1)
        )

    except Exception as e:
        logger.error(f"Sync ingest failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Sync ingest failed: {e}")
    finally:
        db.close()


@router.delete(
    "/clear",
    response_model=ClearResponse,
    responses={
        400: {"description": "No filter parameters provided"},
        500: {"description": "Database error"},
    },
)
async def sync_clear(
    user_id: Annotated[Optional[int], Query(description="Delete docs for this user ID")] = None,
    filename_pattern: Annotated[Optional[str], Query(description="SQL LIKE pattern for filename")] = None,
):
    """Delete documents (and their chunks) from the Pi database.

    Called by the Processing Server after it deletes docs locally, so both
    databases stay in sync.  At least one filter must be supplied.
    """
    if user_id is None and not filename_pattern:
        raise HTTPException(status_code=400, detail="Provide user_id and/or filename_pattern")

    conditions: list[str] = []
    params: list = []
    if user_id is not None:
        conditions.append("user_id = %s")
        params.append(user_id)
    if filename_pattern:
        conditions.append("filename LIKE %s")
        params.append(filename_pattern)

    where = " AND ".join(conditions)
    db = get_db_connection()
    try:
        doc_result = db.execute_query(
            f"SELECT COUNT(*) AS n FROM documents WHERE {where}", tuple(params)
        )
        chunk_result = db.execute_query(
            f"SELECT COUNT(*) AS n FROM chunks "
            f"WHERE document_id IN (SELECT id FROM documents WHERE {where})",
            tuple(params),
        )
        docs_n = doc_result[0]["n"] if doc_result else 0
        chunks_n = chunk_result[0]["n"] if chunk_result else 0

        db.execute_query(f"DELETE FROM documents WHERE {where}", tuple(params))
        logger.info(
            f"Cleared {docs_n} documents and {chunks_n} chunks "
            f"(user_id={user_id}, pattern={filename_pattern})"
        )
        return ClearResponse(documents_deleted=docs_n, chunks_deleted=chunks_n)
    except Exception as e:
        logger.error(f"sync_clear failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Clear failed: {e}")
    finally:
        db.close()


@router.get("/stats", response_model=StatsResponse)
async def sync_stats():
    """Return document and chunk counts for integrity verification."""
    db = get_db_connection()
    try:
        doc_result = db.execute_query("SELECT COUNT(*) AS n FROM documents")
        chunk_result = db.execute_query("SELECT COUNT(*) AS n FROM chunks")
        return StatsResponse(
            document_count=doc_result[0]['n'] if doc_result else 0,
            chunk_count=chunk_result[0]['n'] if chunk_result else 0
        )
    except Exception as e:
        logger.error(f"Failed to get sync stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve stats")
    finally:
        db.close()
