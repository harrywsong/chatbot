"""API endpoints for document management."""
import logging
from fastapi import APIRouter, HTTPException, Query
from database.connection import DatabaseConnection

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/documents")
async def get_documents(user_id: int = Query(..., description="User ID")):
    """Get all documents for a specific user.
    
    Args:
        user_id: User ID to fetch documents for
        
    Returns:
        List of documents with metadata
    """
    try:
        db = DatabaseConnection()
        
        query = """
            SELECT id, filename, file_type, upload_timestamp, detected_languages
            FROM documents
            WHERE user_id = %s
            ORDER BY upload_timestamp DESC
        """
        
        documents = db.execute_query(query, (user_id,))
        
        return documents if documents else []
        
    except Exception as e:
        logger.error(f"Failed to fetch documents for user {user_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch documents: {str(e)}"
        )
