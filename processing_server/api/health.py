"""Health check endpoint for Processing Server."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from datetime import datetime
import os
from database.connection import DatabaseConnection

router = APIRouter()


class HealthResponse(BaseModel):
    """Health check response model."""
    status: str
    timestamp: datetime
    database: bool
    processing_server: bool
    message: str


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint.
    
    Returns:
        HealthResponse with system status
    """
    # Check if running on Processing Server
    is_processing_server = os.getenv('PROCESSING_SERVER', 'false').lower() == 'true'
    
    if not is_processing_server:
        raise HTTPException(
            status_code=500,
            detail="CRITICAL: Processing Server components must run ONLY on the personal computer with RTX 4080"
        )
    
    # Check database connection
    db = DatabaseConnection()
    db_healthy = db.health_check()
    db.close()
    
    # Determine overall status
    if db_healthy:
        status = "healthy"
        message = "All systems operational"
    else:
        status = "degraded"
        message = "Database connection failed"
    
    return HealthResponse(
        status=status,
        timestamp=datetime.now(),
        database=db_healthy,
        processing_server=is_processing_server,
        message=message
    )
