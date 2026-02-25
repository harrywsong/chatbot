"""User service for managing hardcoded users."""
from typing import Optional, List
from uuid import uuid4
from datetime import datetime
import logging

from database.connection import DatabaseConnection
from models.user import User, UserSession, validate_user_id, InvalidUserError

logger = logging.getLogger(__name__)


class UserService:
    """Service for managing users and sessions."""
    
    def __init__(self, db: DatabaseConnection):
        """Initialize user service.
        
        Args:
            db: Database connection instance
        """
        self.db = db
        self._sessions = {}  # In-memory session storage: {session_id: UserSession}
    
    def get_user(self, user_id: int) -> Optional[User]:
        """Get user by ID.
        
        Args:
            user_id: User ID (1, 2, or 3)
            
        Returns:
            User object if found, None otherwise
            
        Raises:
            InvalidUserError: If user_id is not 1, 2, or 3
        """
        validate_user_id(user_id)
        
        query = "SELECT id, username, display_name FROM users WHERE id = %s"
        result = self.db.execute_query(query, (user_id,))
        
        if result:
            row = result[0]
            return User(
                id=row['id'],
                username=row['username'],
                display_name=row['display_name']
            )
        return None
    
    def get_all_users(self) -> List[User]:
        """Get all hardcoded users.
        
        Returns:
            List of all User objects
        """
        query = "SELECT id, username, display_name FROM users ORDER BY id"
        results = self.db.execute_query(query)
        
        return [
            User(
                id=row['id'],
                username=row['username'],
                display_name=row['display_name']
            )
            for row in results
        ]
    
    def create_session(self, user_id: int) -> UserSession:
        """Create a new user session.
        
        Args:
            user_id: User ID (1, 2, or 3)
            
        Returns:
            UserSession object
            
        Raises:
            InvalidUserError: If user_id is not 1, 2, or 3
        """
        validate_user_id(user_id)
        
        # Verify user exists
        user = self.get_user(user_id)
        if not user:
            raise ValueError(f"User with ID {user_id} not found in database")
        
        # Create session
        session_id = uuid4()
        session = UserSession(
            session_id=session_id,
            user_id=user_id,
            created_at=datetime.now()
        )
        
        # Store in memory
        self._sessions[session_id] = session
        
        logger.info(f"Created session {session_id} for user {user_id} ({user.username})")
        return session
    
    def get_session(self, session_id) -> Optional[UserSession]:
        """Get session by ID.
        
        Args:
            session_id: Session UUID
            
        Returns:
            UserSession if found, None otherwise
        """
        return self._sessions.get(session_id)
    
    def terminate_session(self, session_id) -> bool:
        """Terminate a user session (logout).
        
        Args:
            session_id: Session UUID to terminate
            
        Returns:
            True if session was terminated, False if session not found
        """
        if session_id in self._sessions:
            session = self._sessions[session_id]
            del self._sessions[session_id]
            logger.info(f"Terminated session {session_id} for user {session.user_id}")
            return True
        return False
    
    def get_active_sessions(self) -> List[UserSession]:
        """Get all active sessions.
        
        Returns:
            List of active UserSession objects
        """
        return list(self._sessions.values())
