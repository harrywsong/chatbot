"""
Delete API endpoints for Processing Server

Provides endpoints to delete documents and chunks from the database.
Deletes are propagated to the Raspberry Pi so both databases stay in sync.
"""

import logging
import os
from typing import Annotated, Optional

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from database.connection import DatabaseConnection

logger = logging.getLogger(__name__)

router = APIRouter()


class DeleteResponse(BaseModel):
    """Response model for delete operations."""
    success: bool
    documents_deleted: int
    chunks_deleted: int
    message: str


def _propagate_to_pi(user_id: Optional[int], filename_pattern: Optional[str]) -> str:
    """Delete matching docs from the Pi. Returns a short status string."""
    pi_api_url = os.getenv('PI_API_URL', 'http://192.168.1.139:9001')
    pi_params: dict = {}
    if user_id is not None:
        pi_params['user_id'] = user_id
    if filename_pattern:
        pi_params['filename_pattern'] = filename_pattern
    try:
        resp = httpx.delete(
            f"{pi_api_url}/sync/clear",
            params=pi_params,
            timeout=10.0,
        )
        resp.raise_for_status()
        data = resp.json()
        return f" Pi: removed {data['documents_deleted']} doc(s)."
    except Exception as e:
        logger.warning(f"Pi delete propagation failed (Pi may be offline): {e}")
        return " Pi: unreachable — delete manually or re-sync when Pi is online."


@router.delete(
    "/delete-documents",
    response_model=DeleteResponse,
    responses={
        400: {"description": "Missing or invalid filter parameters"},
        500: {"description": "Database error"},
    },
)
async def delete_documents(
    user_id: Annotated[Optional[int], Query(description="User ID to filter by (1, 2, or 3)")] = None,
    filename_pattern: Annotated[Optional[str], Query(description="SQL LIKE pattern for filename")] = None,
):
    """
    Delete documents and their chunks from the local database, then propagate
    the same delete to the Raspberry Pi so both databases stay in sync.

    At least one of user_id or filename_pattern must be provided.
    """
    if user_id is None and not filename_pattern:
        raise HTTPException(
            status_code=400,
            detail="At least one of user_id or filename_pattern must be provided"
        )

    if user_id is not None and user_id not in (1, 2, 3):
        raise HTTPException(
            status_code=400,
            detail="user_id must be 1, 2, or 3"
        )

    try:
        db = DatabaseConnection()

        where_conditions = []
        params = []

        if user_id is not None:
            where_conditions.append("user_id = %s")
            params.append(user_id)
        if filename_pattern:
            where_conditions.append("filename LIKE %s")
            params.append(filename_pattern)

        where_clause = " AND ".join(where_conditions)

        result = db.execute_query(
            f"SELECT COUNT(*) as count FROM documents WHERE {where_clause}",
            tuple(params)
        )
        documents_count = result[0]['count'] if result else 0

        result = db.execute_query(
            f"SELECT COUNT(*) as count FROM chunks "
            f"WHERE document_id IN (SELECT id FROM documents WHERE {where_clause})",
            tuple(params)
        )
        chunks_count = result[0]['count'] if result else 0

        if documents_count == 0:
            return DeleteResponse(
                success=True,
                documents_deleted=0,
                chunks_deleted=0,
                message="No documents found matching the criteria"
            )

        db.execute_query(f"DELETE FROM documents WHERE {where_clause}", tuple(params))
        logger.info(
            f"Deleted {documents_count} documents and {chunks_count} chunks "
            f"(user_id={user_id}, pattern={filename_pattern})"
        )

        pi_note = _propagate_to_pi(user_id, filename_pattern)

        return DeleteResponse(
            success=True,
            documents_deleted=documents_count,
            chunks_deleted=chunks_count,
            message=(
                f"Deleted {documents_count} document(s) and {chunks_count} chunk(s) locally.{pi_note}"
            )
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete documents: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to delete documents: {str(e)}"
        )
