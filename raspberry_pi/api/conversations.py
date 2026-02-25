"""Conversation management endpoints."""
import logging
from typing import List
from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel
from uuid import UUID
from datetime import datetime

from services.conversation_manager import ConversationManager
from models.conversation import ConversationSummary, Message, UnauthorizedError
from models.user import validate_user_id, InvalidUserError
from database.connection import get_db_connection

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/conversations")


class CreateConversationRequest(BaseModel):
    """Request model for creating a conversation."""
    user_id: int
    title: str | None = None


class CreateConversationResponse(BaseModel):
    """Response model for creating a conversation."""
    id: UUID  # Changed from conversation_id to match frontend expectation
    user_id: int
    created_at: datetime
    updated_at: datetime
    title: str | None


class ConversationSummaryResponse(BaseModel):
    """Response model for conversation summary."""
    id: UUID
    user_id: int
    created_at: datetime
    updated_at: datetime
    title: str | None
    first_message_preview: str | None
    message_count: int


class MessageResponse(BaseModel):
    """Response model for a message."""
    id: UUID
    conversation_id: UUID
    role: str
    content: str
    timestamp: datetime
    sources: List[UUID] | None


class DeleteConversationResponse(BaseModel):
    """Response model for deleting a conversation."""
    message: str


def get_conversation_manager() -> ConversationManager:
    """Dependency to get ConversationManager instance."""
    db = get_db_connection()
    return ConversationManager(db)


@router.get("", response_model=List[ConversationSummaryResponse])
async def list_conversations(
    user_id: int,
    conversation_manager: ConversationManager = Depends(get_conversation_manager)
):
    """
    List all conversations for a user.
    
    Args:
        user_id: ID of the user (query parameter)
        conversation_manager: ConversationManager dependency
        
    Returns:
        List of ConversationSummaryResponse objects
        
    Raises:
        HTTPException 400: If user_id is invalid
    """
    try:
        validate_user_id(user_id)
        
        conversations = conversation_manager.get_user_conversations(user_id)
        
        return [
            ConversationSummaryResponse(
                id=conv.id,
                user_id=conv.user_id,
                created_at=conv.created_at,
                updated_at=conv.updated_at,
                title=conv.title,
                first_message_preview=conv.first_message_preview,
                message_count=conv.message_count
            )
            for conv in conversations
        ]
    except InvalidUserError as e:
        logger.warning(f"Invalid user_id in list_conversations: {user_id}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to list conversations: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("", response_model=CreateConversationResponse)
async def create_conversation(
    request: CreateConversationRequest,
    conversation_manager: ConversationManager = Depends(get_conversation_manager)
):
    """
    Create a new conversation for a user.
    
    Args:
        request: CreateConversationRequest with user_id and optional title
        conversation_manager: ConversationManager dependency
        
    Returns:
        CreateConversationResponse with conversation_id
        
    Raises:
        HTTPException 400: If user_id is invalid
    """
    try:
        validate_user_id(request.user_id)
        
        conversation_id = conversation_manager.create_conversation(
            user_id=request.user_id,
            title=request.title
        )
        
        logger.info(f"Created conversation {conversation_id} for user {request.user_id}")
        
        return CreateConversationResponse(
            id=conversation_id,
            user_id=request.user_id,
            created_at=datetime.now(),
            updated_at=datetime.now(),
            title=request.title
        )
    except InvalidUserError as e:
        logger.warning(f"Invalid user_id in create_conversation: {request.user_id}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to create conversation: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/{conversation_id}", response_model=List[MessageResponse])
async def get_conversation_history(
    conversation_id: UUID,
    user_id: int,
    conversation_manager: ConversationManager = Depends(get_conversation_manager)
):
    """
    Get message history for a conversation.
    
    Args:
        conversation_id: UUID of the conversation (path parameter)
        user_id: ID of the user (query parameter, for authorization)
        conversation_manager: ConversationManager dependency
        
    Returns:
        List of MessageResponse objects
        
    Raises:
        HTTPException 400: If user_id is invalid
        HTTPException 403: If user is not authorized to access conversation
    """
    try:
        validate_user_id(user_id)
        
        messages = conversation_manager.get_conversation_history(
            conversation_id=conversation_id,
            user_id=user_id
        )
        
        return [
            MessageResponse(
                id=msg.id,
                conversation_id=msg.conversation_id,
                role=msg.role,
                content=msg.content,
                timestamp=msg.timestamp,
                sources=msg.sources
            )
            for msg in messages
        ]
    except InvalidUserError as e:
        logger.warning(f"Invalid user_id in get_conversation_history: {user_id}")
        raise HTTPException(status_code=400, detail=str(e))
    except UnauthorizedError as e:
        logger.warning(
            f"Unauthorized access attempt: user {user_id} tried to access "
            f"conversation {conversation_id}"
        )
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to get conversation history: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/{conversation_id}", response_model=DeleteConversationResponse)
async def delete_conversation(
    conversation_id: UUID,
    user_id: int,
    conversation_manager: ConversationManager = Depends(get_conversation_manager)
):
    """
    Delete a conversation and all its messages.
    
    Args:
        conversation_id: UUID of the conversation (path parameter)
        user_id: ID of the user (query parameter, for authorization)
        conversation_manager: ConversationManager dependency
        
    Returns:
        DeleteConversationResponse with success message
        
    Raises:
        HTTPException 400: If user_id is invalid
        HTTPException 403: If user is not authorized to delete conversation
    """
    try:
        validate_user_id(user_id)
        
        conversation_manager.delete_conversation(
            conversation_id=conversation_id,
            user_id=user_id
        )
        
        logger.info(f"Deleted conversation {conversation_id} for user {user_id}")
        
        return DeleteConversationResponse(
            message=f"Conversation {conversation_id} deleted successfully"
        )
    except InvalidUserError as e:
        logger.warning(f"Invalid user_id in delete_conversation: {user_id}")
        raise HTTPException(status_code=400, detail=str(e))
    except UnauthorizedError as e:
        logger.warning(
            f"Unauthorized delete attempt: user {user_id} tried to delete "
            f"conversation {conversation_id}"
        )
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to delete conversation: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# ---------------------------------------------------------------------------
# POST /{conversation_id}/messages
# Called by the local_service after generating a response locally so that
# conversation history is persisted on the Pi.
# ---------------------------------------------------------------------------

class AddMessageRequest(BaseModel):
    user_id: int
    role: str           # 'user' or 'assistant'
    content: str
    sources: List[str] | None = None


class AddMessageResponse(BaseModel):
    message_id: UUID


@router.post("/{conversation_id}/messages", response_model=AddMessageResponse)
async def add_message(
    conversation_id: UUID,
    request: AddMessageRequest,
    conversation_manager: ConversationManager = Depends(get_conversation_manager)
):
    """
    Store a single message in a conversation.

    Called by the local_service (running on the user's machine) after it has
    generated a response using its local Ollama instance, so that conversation
    history is kept on the Pi.
    """
    try:
        validate_user_id(request.user_id)

        message_id = conversation_manager.add_message(
            conversation_id=conversation_id,
            user_id=request.user_id,
            role=request.role,
            content=request.content,
            sources=request.sources
        )

        return AddMessageResponse(message_id=message_id)

    except InvalidUserError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except UnauthorizedError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to add message: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
