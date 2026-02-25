"""API endpoints for HTTP-based data synchronization to Raspberry Pi."""
import logging
import os
from datetime import datetime

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from database.connection import DatabaseConnection
from services.sync_manager import SyncManager

logger = logging.getLogger(__name__)

router = APIRouter()


class SyncResponse(BaseModel):
    success: bool
    documents_synced: int
    chunks_synced: int
    duration: float
    errors: list[str]
    message: str


def _make_sync_manager() -> SyncManager:
    pi_api_url = os.getenv('PI_API_URL', 'http://192.168.1.139:9001')
    return SyncManager(
        source_db=DatabaseConnection(),
        pi_api_url=pi_api_url,
    )


@router.post("/sync/full", response_model=SyncResponse)
async def sync_full():
    """POST all documents and chunks to the Pi via HTTP bulk ingest."""
    try:
        logger.info("Full sync requested")
        sync_manager = _make_sync_manager()
        result = sync_manager.sync_full()

        message = (
            f"Synced {result.documents_synced} documents and "
            f"{result.chunks_synced} chunks in {result.duration:.2f}s"
        )
        if not result.success:
            message = f"Sync completed with errors: {', '.join(result.errors)}"

        logger.info(message)
        return SyncResponse(
            success=result.success,
            documents_synced=result.documents_synced,
            chunks_synced=result.chunks_synced,
            duration=result.duration,
            errors=result.errors,
            message=message,
        )

    except Exception as e:
        logger.error(f"Full sync failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Sync failed: {e}")


@router.post("/sync/incremental", response_model=SyncResponse)
async def sync_incremental(since: datetime):
    """POST only documents uploaded after *since* to the Pi."""
    try:
        logger.info(f"Incremental sync requested since {since}")
        sync_manager = _make_sync_manager()
        result = sync_manager.sync_incremental(since)

        message = (
            f"Synced {result.documents_synced} documents and "
            f"{result.chunks_synced} chunks in {result.duration:.2f}s"
        )
        if not result.success:
            message = f"Sync completed with errors: {', '.join(result.errors)}"

        logger.info(message)
        return SyncResponse(
            success=result.success,
            documents_synced=result.documents_synced,
            chunks_synced=result.chunks_synced,
            duration=result.duration,
            errors=result.errors,
            message=message,
        )

    except Exception as e:
        logger.error(f"Incremental sync failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Sync failed: {e}")


@router.get("/sync/status")
async def sync_status():
    """Return local document/chunk counts and Pi integrity stats."""
    source_db = DatabaseConnection()
    pi_api_url = os.getenv('PI_API_URL', 'http://192.168.1.139:9001')

    try:
        doc_result = source_db.execute_query("SELECT COUNT(*) as count FROM documents")
        chunk_result = source_db.execute_query("SELECT COUNT(*) as count FROM chunks")
        source_doc_count = doc_result[0]['count'] if doc_result else 0
        source_chunk_count = chunk_result[0]['count'] if chunk_result else 0

        user_counts = {}
        for user_id in [1, 2, 3]:
            r = source_db.execute_query(
                "SELECT COUNT(*) as count FROM chunks WHERE user_id = %s", (user_id,)
            )
            user_counts[f"user_{user_id}"] = r[0]['count'] if r else 0

        # Fetch Pi counts (best-effort)
        pi_stats = {}
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{pi_api_url}/sync/stats")
            if resp.status_code == 200:
                pi_stats = resp.json()
        except Exception as e:
            logger.warning(f"Could not reach Pi for stats: {e}")

        return {
            "source": {
                "documents": source_doc_count,
                "chunks": source_chunk_count,
                "by_user": user_counts,
            },
            "raspberry_pi": pi_stats,
            "pi_api_url": pi_api_url,
        }

    except Exception as e:
        logger.error(f"Failed to get sync status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get sync status: {e}")
