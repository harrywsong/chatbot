"""Response models for chatbot interactions."""
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from models.document import DocumentMetadata


@dataclass
class Response:
    """Chatbot response with source citations."""
    answer: str
    sources: List[DocumentMetadata]
    confidence: float
    query_language: str
    response_language: str


@dataclass
class ChatResponse:
    """Complete chat interaction response."""
    conversation_id: UUID
    response: Response
    timestamp: datetime


class ValidationError(Exception):
    """Raised when input validation fails."""
    pass


class ServiceUnavailableError(Exception):
    """Raised when a required service is unavailable."""
    pass
