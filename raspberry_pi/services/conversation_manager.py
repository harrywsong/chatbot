"""Conversation Manager for multi-conversation support."""
import logging
from datetime import datetime
from typing import List, Optional
from uuid import UUID, uuid4

from models.conversation import (
    Conversation,
    ConversationSummary,
    Message,
    UnauthorizedError
)
from database.connection import DatabaseConnection

logger = logging.getLogger(__name__)


class ConversationManager:
    """Manages multiple conversations per user with isolation."""
    
    def __init__(self, db_connection: DatabaseConnection):
        """Initialize conversation manager with database connection.
        
        Args:
            db_connection: Database connection instance
        """
        self.db = db_connection
    
    def create_conversation(
        self, 
        user_id: int, 
        title: Optional[str] = None
    ) -> UUID:
        """Create a new conversation for a user.
        
        Args:
            user_id: ID of the user creating the conversation
            title: Optional conversation title
            
        Returns:
            UUID of the new conversation
        """
        conversation_id = uuid4()
        now = datetime.now()
        
        query = """
            INSERT INTO conversations (id, user_id, created_at, updated_at, title)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id
        """
        
        try:
            result = self.db.execute_query(
                query,
                (str(conversation_id), user_id, now, now, title)
            )
            logger.info(
                f"Created conversation {conversation_id} for user {user_id}"
            )
            return conversation_id
        except Exception as e:
            logger.error(f"Failed to create conversation: {e}")
            raise
    
    def get_user_conversations(self, user_id: int) -> List[ConversationSummary]:
        """Get all conversations for a user.
        
        Args:
            user_id: ID of the user
            
        Returns:
            List of ConversationSummary objects ordered by updated_at DESC
        """
        query = """
            SELECT 
                c.id,
                c.user_id,
                c.created_at,
                c.updated_at,
                c.title,
                (
                    SELECT content 
                    FROM messages 
                    WHERE conversation_id = c.id 
                    ORDER BY timestamp ASC 
                    LIMIT 1
                ) as first_message_preview,
                (
                    SELECT COUNT(*) 
                    FROM messages 
                    WHERE conversation_id = c.id
                ) as message_count
            FROM conversations c
            WHERE c.user_id = %s
            ORDER BY c.updated_at DESC
        """
        
        try:
            results = self.db.execute_query(query, (user_id,))
            
            conversations = []
            for row in results:
                # Truncate preview to 100 characters
                preview = row['first_message_preview']
                if preview and len(preview) > 100:
                    preview = preview[:97] + "..."
                
                conversations.append(ConversationSummary(
                    id=row['id'],
                    user_id=row['user_id'],
                    created_at=row['created_at'],
                    updated_at=row['updated_at'],
                    title=row['title'],
                    first_message_preview=preview,
                    message_count=row['message_count']
                ))
            
            logger.info(
                f"Retrieved {len(conversations)} conversations for user {user_id}"
            )
            return conversations
        except Exception as e:
            logger.error(f"Failed to get user conversations: {e}")
            raise
    
    def get_conversation_history(
        self, 
        conversation_id: UUID, 
        user_id: int
    ) -> List[Message]:
        """Get message history for a conversation.
        
        Args:
            conversation_id: ID of the conversation
            user_id: ID of the user (for authorization)
            
        Returns:
            List of Message objects in chronological order
            
        Raises:
            UnauthorizedError: If conversation doesn't belong to user
        """
        # First verify ownership
        self._verify_conversation_ownership(conversation_id, user_id)
        
        query = """
            SELECT id, conversation_id, role, content, timestamp, sources
            FROM messages
            WHERE conversation_id = %s
            ORDER BY timestamp ASC
        """
        
        try:
            results = self.db.execute_query(query, (str(conversation_id),))
            
            messages = []
            for row in results:
                messages.append(Message(
                    id=row['id'],
                    conversation_id=row['conversation_id'],
                    role=row['role'],
                    content=row['content'],
                    timestamp=row['timestamp'],
                    sources=row['sources']
                ))
            
            logger.info(
                f"Retrieved {len(messages)} messages for conversation {conversation_id}"
            )
            return messages
        except UnauthorizedError:
            raise
        except Exception as e:
            logger.error(f"Failed to get conversation history: {e}")
            raise
    
    def add_message(
        self,
        conversation_id: UUID,
        user_id: int,
        role: str,
        content: str,
        sources: Optional[List[str]] = None
    ) -> UUID:
        """Add a message to a conversation.
        
        Args:
            conversation_id: ID of the conversation
            user_id: ID of the user (for authorization)
            role: 'user' or 'assistant'
            content: Message content
            sources: Optional list of document ID strings used for response
            
        Returns:
            UUID of the new message
            
        Raises:
            UnauthorizedError: If conversation doesn't belong to user
            ValueError: If role is not 'user' or 'assistant'
        """
        # Validate role
        if role not in ('user', 'assistant'):
            raise ValueError(f"Invalid role: {role}. Must be 'user' or 'assistant'")
        
        # Verify ownership
        self._verify_conversation_ownership(conversation_id, user_id)
        
        message_id = uuid4()
        now = datetime.now()
        
        # Convert sources list to JSON format (PostgreSQL JSONB)
        import json
        sources_json = json.dumps(sources) if sources else None
        
        # Insert message
        message_query = """
            INSERT INTO messages (id, conversation_id, role, content, timestamp, sources)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id
        """
        
        # Update conversation updated_at
        update_query = """
            UPDATE conversations
            SET updated_at = %s
            WHERE id = %s
        """
        
        try:
            # Insert message
            result = self.db.execute_query(
                message_query,
                (str(message_id), str(conversation_id), role, content, now, sources_json)
            )
            
            # Update conversation timestamp
            self.db.execute_query(update_query, (now, str(conversation_id)))
            
            logger.info(
                f"Added {role} message {message_id} to conversation {conversation_id}"
            )
            return message_id
        except UnauthorizedError:
            raise
        except Exception as e:
            logger.error(f"Failed to add message: {e}")
            raise
    
    def delete_conversation(self, conversation_id: UUID, user_id: int) -> None:
        """Delete a conversation and all its messages.
        
        Args:
            conversation_id: ID of the conversation
            user_id: ID of the user (for authorization)
            
        Raises:
            UnauthorizedError: If conversation doesn't belong to user
        """
        # Verify ownership
        self._verify_conversation_ownership(conversation_id, user_id)
        
        query = """
            DELETE FROM conversations
            WHERE id = %s
        """
        
        try:
            self.db.execute_query(query, (str(conversation_id),))
            logger.info(
                f"Deleted conversation {conversation_id} for user {user_id}"
            )
        except UnauthorizedError:
            raise
        except Exception as e:
            logger.error(f"Failed to delete conversation: {e}")
            raise
    
    def _verify_conversation_ownership(
        self, 
        conversation_id: UUID, 
        user_id: int
    ) -> None:
        """Verify that a conversation belongs to a user.
        
        Args:
            conversation_id: ID of the conversation
            user_id: ID of the user
            
        Raises:
            UnauthorizedError: If conversation doesn't belong to user
        """
        query = """
            SELECT user_id
            FROM conversations
            WHERE id = %s
        """
        
        try:
            result = self.db.execute_query(query, (str(conversation_id),))
            
            if not result:
                raise UnauthorizedError(user_id, conversation_id)
            
            conversation_user_id = result[0]['user_id']
            if conversation_user_id != user_id:
                raise UnauthorizedError(user_id, conversation_id)
        except UnauthorizedError:
            raise
        except Exception as e:
            logger.error(f"Failed to verify conversation ownership: {e}")
            raise
