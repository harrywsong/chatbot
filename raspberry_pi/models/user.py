"""User models and validation for hardcoded users."""
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID
from typing import Optional


class InvalidUserError(Exception):
    """Raised when user_id is not 1, 2, or 3."""
    
    def __init__(self, user_id: int):
        self.user_id = user_id
        super().__init__(
            f"Invalid user_id: {user_id}. Must be 1 (harry), 2 (ryan), or 3 (mom)"
        )


@dataclass
class User:
    """Hardcoded user model."""
    id: int  # 1, 2, or 3
    username: str  # 'harry', 'ryan', 'mom'
    display_name: str  # 'Harry', 'Ryan', 'Mom'


@dataclass
class UserSession:
    """Active user session."""
    session_id: UUID
    user_id: int
    created_at: datetime


def validate_user_id(user_id: int) -> None:
    """Validate that user_id is one of the three valid values.
    
    Args:
        user_id: The user ID to validate
        
    Raises:
        InvalidUserError: If user_id is not 1, 2, or 3
    """
    if user_id not in (1, 2, 3):
        raise InvalidUserError(user_id)
