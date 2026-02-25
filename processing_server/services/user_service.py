"""User service for managing hardcoded users."""
from typing import Optional, List
import logging

from database.connection import DatabaseConnection
from models.user import User, validate_user_id, InvalidUserError

logger = logging.getLogger(__name__)


class UserService:
    """Service for managing users."""
    
    def __init__(self, db: DatabaseConnection):
        """Initialize user service.
        
        Args:
            db: Database connection instance
        """
        self.db = db
    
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
