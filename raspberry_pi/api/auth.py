"""Authentication endpoints for user selection and logout."""
import logging
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from uuid import UUID

from services.user_service import UserService
from models.user import UserSession, InvalidUserError
from database.connection import get_db_connection

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth")


class SelectUserRequest(BaseModel):
    """Request model for user selection."""
    user_id: int


class SelectUserResponse(BaseModel):
    """Response model for user selection."""
    session_id: UUID
    user_id: int
    username: str
    display_name: str


class LogoutResponse(BaseModel):
    """Response model for logout."""
    message: str


def get_user_service() -> UserService:
    """Dependency to get UserService instance."""
    db = get_db_connection()
    return UserService(db)


@router.post("/select", response_model=SelectUserResponse)
async def select_user(
    request: SelectUserRequest,
    user_service: UserService = Depends(get_user_service)
):
    """
    Select user and create session (no password required).
    
    Args:
        request: SelectUserRequest with user_id (1, 2, or 3)
        user_service: UserService dependency
        
    Returns:
        SelectUserResponse with session_id and user info
        
    Raises:
        HTTPException 400: If user_id is invalid
    """
    try:
        # Create session
        session = user_service.create_session(request.user_id)
        
        # Get user info
        user = user_service.get_user(request.user_id)
        
        logger.info(f"User {user.username} (ID {user.id}) selected")
        
        return SelectUserResponse(
            session_id=session.session_id,
            user_id=user.id,
            username=user.username,
            display_name=user.display_name
        )
    except InvalidUserError as e:
        logger.warning(f"Invalid user_id attempted: {request.user_id}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to select user: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


class LogoutRequest(BaseModel):
    """Request model for logout."""
    session_id: UUID


@router.post("/logout", response_model=LogoutResponse)
async def logout(
    request: LogoutRequest,
    user_service: UserService = Depends(get_user_service)
):
    """
    Logout user and terminate session.
    
    Args:
        request: LogoutRequest with session_id
        user_service: UserService dependency
        
    Returns:
        LogoutResponse with success message
        
    Raises:
        HTTPException 404: If session not found
    """
    try:
        success = user_service.terminate_session(request.session_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Session not found")
        
        logger.info(f"Session {request.session_id} logged out")
        
        return LogoutResponse(message="Logged out successfully")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to logout: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
