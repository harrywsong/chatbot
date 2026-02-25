"""Health check endpoint for Raspberry Pi."""
from fastapi import APIRouter
from pydantic import BaseModel
from datetime import datetime
from database.connection import DatabaseConnection

router = APIRouter()


class HealthResponse(BaseModel):
    """Health check response model."""
    status: str
    timestamp: datetime
    database: bool
    message: str


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint.
    
    Returns:
        HealthResponse with system status
    """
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
        message=message
    )
