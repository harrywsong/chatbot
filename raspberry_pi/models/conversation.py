"""Conversation models for multi-conversation support."""
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID
from typing import Optional, List


class UnauthorizedError(Exception):
    """Raised when user attempts to access another user's conversation."""
    
    def __init__(self, user_id: int, conversation_id: UUID):
        self.user_id = user_id
        self.conversation_id = conversation_id
        super().__init__(
            f"User {user_id} is not authorized to access conversation {conversation_id}"
        )


@dataclass
class Conversation:
    """Conversation model."""
    id: UUID
    user_id: int
    created_at: datetime
    updated_at: datetime
    title: Optional[str] = None


@dataclass
class ConversationSummary:
    """Summary of a conversation for list display."""
    id: UUID
    user_id: int
    created_at: datetime
    updated_at: datetime
    title: Optional[str]
    first_message_preview: Optional[str]
    message_count: int


@dataclass
class Message:
    """Message in a conversation."""
    id: UUID
    conversation_id: UUID
    role: str  # 'user' or 'assistant'
    content: str
    timestamp: datetime
    sources: Optional[List[UUID]] = None  # Document IDs used for response
