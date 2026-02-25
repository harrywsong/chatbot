"""Unit tests for ConversationManager."""
import pytest
from uuid import UUID, uuid4
from datetime import datetime
from unittest.mock import Mock, MagicMock

from services.conversation_manager import ConversationManager
from models.conversation import (
    Conversation,
    ConversationSummary,
    Message,
    UnauthorizedError
)


@pytest.fixture
def mock_db():
    """Create a mock database connection."""
    return Mock()


@pytest.fixture
def conversation_manager(mock_db):
    """Create a ConversationManager instance with mock database."""
    return ConversationManager(mock_db)


class TestCreateConversation:
    """Tests for create_conversation method."""
    
    def test_create_conversation_with_title(self, conversation_manager, mock_db):
        """Test creating a conversation with a title."""
        # Setup
        user_id = 1
        title = "Test Conversation"
        mock_db.execute_query.return_value = [{'id': uuid4()}]
        
        # Execute
        conversation_id = conversation_manager.create_conversation(user_id, title)
        
        # Verify
        assert isinstance(conversation_id, UUID)
        mock_db.execute_query.assert_called_once()
        call_args = mock_db.execute_query.call_args
        assert call_args[0][1][1] == user_id  # user_id parameter
        assert call_args[0][1][4] == title  # title parameter
    
    def test_create_conversation_without_title(self, conversation_manager, mock_db):
        """Test creating a conversation without a title."""
        # Setup
        user_id = 2
        mock_db.execute_query.return_value = [{'id': uuid4()}]
        
        # Execute
        conversation_id = conversation_manager.create_conversation(user_id)
        
        # Verify
        assert isinstance(conversation_id, UUID)
        mock_db.execute_query.assert_called_once()
        call_args = mock_db.execute_query.call_args
        assert call_args[0][1][1] == user_id
        assert call_args[0][1][4] is None  # title is None


class TestGetUserConversations:
    """Tests for get_user_conversations method."""
    
    def test_get_user_conversations_returns_list(self, conversation_manager, mock_db):
        """Test getting conversations for a user."""
        # Setup
        user_id = 1
        conv_id = uuid4()
        now = datetime.now()
        
        mock_db.execute_query.return_value = [
            {
                'id': conv_id,
                'user_id': user_id,
                'created_at': now,
                'updated_at': now,
                'title': 'Test Conversation',
                'first_message_preview': 'Hello, this is a test message',
                'message_count': 5
            }
        ]
        
        # Execute
        conversations = conversation_manager.get_user_conversations(user_id)
        
        # Verify
        assert len(conversations) == 1
        assert isinstance(conversations[0], ConversationSummary)
        assert conversations[0].id == conv_id
        assert conversations[0].user_id == user_id
        assert conversations[0].title == 'Test Conversation'
        assert conversations[0].message_count == 5
    
    def test_get_user_conversations_truncates_long_preview(
        self, conversation_manager, mock_db
    ):
        """Test that long message previews are truncated."""
        # Setup
        user_id = 1
        long_message = "A" * 150  # 150 characters
        
        mock_db.execute_query.return_value = [
            {
                'id': uuid4(),
                'user_id': user_id,
                'created_at': datetime.now(),
                'updated_at': datetime.now(),
                'title': None,
                'first_message_preview': long_message,
                'message_count': 1
            }
        ]
        
        # Execute
        conversations = conversation_manager.get_user_conversations(user_id)
        
        # Verify
        assert len(conversations[0].first_message_preview) == 100
        assert conversations[0].first_message_preview.endswith("...")
    
    def test_get_user_conversations_ordered_by_updated_at(
        self, conversation_manager, mock_db
    ):
        """Test that conversations are ordered by updated_at DESC."""
        # Setup
        user_id = 1
        mock_db.execute_query.return_value = []
        
        # Execute
        conversation_manager.get_user_conversations(user_id)
        
        # Verify query includes ORDER BY updated_at DESC
        call_args = mock_db.execute_query.call_args
        query = call_args[0][0]
        assert "ORDER BY c.updated_at DESC" in query


class TestGetConversationHistory:
    """Tests for get_conversation_history method."""
    
    def test_get_conversation_history_success(self, conversation_manager, mock_db):
        """Test getting conversation history for authorized user."""
        # Setup
        conversation_id = uuid4()
        user_id = 1
        message_id = uuid4()
        now = datetime.now()
        
        # Mock ownership verification
        mock_db.execute_query.side_effect = [
            [{'user_id': user_id}],  # Ownership check
            [  # Messages
                {
                    'id': message_id,
                    'conversation_id': conversation_id,
                    'role': 'user',
                    'content': 'Hello',
                    'timestamp': now,
                    'sources': None
                }
            ]
        ]
        
        # Execute
        messages = conversation_manager.get_conversation_history(
            conversation_id, user_id
        )
        
        # Verify
        assert len(messages) == 1
        assert isinstance(messages[0], Message)
        assert messages[0].id == message_id
        assert messages[0].role == 'user'
        assert messages[0].content == 'Hello'
    
    def test_get_conversation_history_unauthorized(
        self, conversation_manager, mock_db
    ):
        """Test that unauthorized access raises UnauthorizedError."""
        # Setup
        conversation_id = uuid4()
        user_id = 1
        wrong_user_id = 2
        
        # Mock ownership verification - conversation belongs to different user
        mock_db.execute_query.return_value = [{'user_id': wrong_user_id}]
        
        # Execute & Verify
        with pytest.raises(UnauthorizedError) as exc_info:
            conversation_manager.get_conversation_history(conversation_id, user_id)
        
        assert exc_info.value.user_id == user_id
        assert exc_info.value.conversation_id == conversation_id


class TestAddMessage:
    """Tests for add_message method."""
    
    def test_add_message_success(self, conversation_manager, mock_db):
        """Test adding a message to a conversation."""
        # Setup
        conversation_id = uuid4()
        user_id = 1
        role = 'user'
        content = 'Test message'
        
        # Mock ownership verification and message insertion
        mock_db.execute_query.side_effect = [
            [{'user_id': user_id}],  # Ownership check
            [{'id': uuid4()}],  # Message insert
            None  # Update conversation timestamp
        ]
        
        # Execute
        message_id = conversation_manager.add_message(
            conversation_id, user_id, role, content
        )
        
        # Verify
        assert isinstance(message_id, UUID)
        assert mock_db.execute_query.call_count == 3
    
    def test_add_message_with_sources(self, conversation_manager, mock_db):
        """Test adding a message with source documents."""
        # Setup
        conversation_id = uuid4()
        user_id = 1
        role = 'assistant'
        content = 'Response with sources'
        sources = [uuid4(), uuid4()]
        
        # Mock
        mock_db.execute_query.side_effect = [
            [{'user_id': user_id}],
            [{'id': uuid4()}],
            None
        ]
        
        # Execute
        message_id = conversation_manager.add_message(
            conversation_id, user_id, role, content, sources
        )
        
        # Verify
        assert isinstance(message_id, UUID)
    
    def test_add_message_invalid_role(self, conversation_manager, mock_db):
        """Test that invalid role raises ValueError."""
        # Setup
        conversation_id = uuid4()
        user_id = 1
        invalid_role = 'invalid'
        content = 'Test'
        
        # Execute & Verify
        with pytest.raises(ValueError) as exc_info:
            conversation_manager.add_message(
                conversation_id, user_id, invalid_role, content
            )
        
        assert "Invalid role" in str(exc_info.value)
    
    def test_add_message_unauthorized(self, conversation_manager, mock_db):
        """Test that unauthorized access raises UnauthorizedError."""
        # Setup
        conversation_id = uuid4()
        user_id = 1
        wrong_user_id = 2
        
        # Mock ownership verification - conversation belongs to different user
        mock_db.execute_query.return_value = [{'user_id': wrong_user_id}]
        
        # Execute & Verify
        with pytest.raises(UnauthorizedError):
            conversation_manager.add_message(
                conversation_id, user_id, 'user', 'Test'
            )


class TestDeleteConversation:
    """Tests for delete_conversation method."""
    
    def test_delete_conversation_success(self, conversation_manager, mock_db):
        """Test deleting a conversation."""
        # Setup
        conversation_id = uuid4()
        user_id = 1
        
        # Mock ownership verification and deletion
        mock_db.execute_query.side_effect = [
            [{'user_id': user_id}],  # Ownership check
            None  # Delete
        ]
        
        # Execute
        conversation_manager.delete_conversation(conversation_id, user_id)
        
        # Verify
        assert mock_db.execute_query.call_count == 2
    
    def test_delete_conversation_unauthorized(self, conversation_manager, mock_db):
        """Test that unauthorized deletion raises UnauthorizedError."""
        # Setup
        conversation_id = uuid4()
        user_id = 1
        wrong_user_id = 2
        
        # Mock ownership verification - conversation belongs to different user
        mock_db.execute_query.return_value = [{'user_id': wrong_user_id}]
        
        # Execute & Verify
        with pytest.raises(UnauthorizedError):
            conversation_manager.delete_conversation(conversation_id, user_id)


class TestUserIsolation:
    """Tests for user isolation across multiple users."""
    
    def test_user_cannot_access_another_users_conversation(
        self, conversation_manager, mock_db
    ):
        """Test that user 1 cannot access user 2's conversation."""
        # Setup
        conversation_id = uuid4()
        user_1 = 1
        user_2 = 2
        
        # Mock - conversation belongs to user 2
        mock_db.execute_query.return_value = [{'user_id': user_2}]
        
        # Execute & Verify
        with pytest.raises(UnauthorizedError) as exc_info:
            conversation_manager.get_conversation_history(conversation_id, user_1)
        
        assert exc_info.value.user_id == user_1
        assert exc_info.value.conversation_id == conversation_id
    
    def test_user_cannot_add_message_to_another_users_conversation(
        self, conversation_manager, mock_db
    ):
        """Test that user 1 cannot add message to user 2's conversation."""
        # Setup
        conversation_id = uuid4()
        user_1 = 1
        user_2 = 2
        
        # Mock - conversation belongs to user 2
        mock_db.execute_query.return_value = [{'user_id': user_2}]
        
        # Execute & Verify
        with pytest.raises(UnauthorizedError):
            conversation_manager.add_message(
                conversation_id, user_1, 'user', 'Test'
            )
    
    def test_user_cannot_delete_another_users_conversation(
        self, conversation_manager, mock_db
    ):
        """Test that user 1 cannot delete user 2's conversation."""
        # Setup
        conversation_id = uuid4()
        user_1 = 1
        user_2 = 2
        
        # Mock - conversation belongs to user 2
        mock_db.execute_query.return_value = [{'user_id': user_2}]
        
        # Execute & Verify
        with pytest.raises(UnauthorizedError):
            conversation_manager.delete_conversation(conversation_id, user_1)
