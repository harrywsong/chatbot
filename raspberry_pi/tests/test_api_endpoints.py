"""Tests for API endpoints (auth, conversations, query)."""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, MagicMock
from uuid import uuid4, UUID
from datetime import datetime
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

os.environ['DB_HOST'] = 'localhost'
os.environ['DB_NAME'] = 'test_db'

from main import app
from models.user import User, UserSession, InvalidUserError
from models.conversation import ConversationSummary, Message, UnauthorizedError
from models.response import Response, ChatResponse, ValidationError, ServiceUnavailableError
from models.document import DocumentMetadata


# Create a global mock database that can be configured per test
class MockDatabase:
    """Mock database with configurable query responses."""
    
    def __init__(self):
        self.reset()
    
    def reset(self):
        """Reset to default empty responses."""
        self._query_responses = {}
        self._default_response = []
    
    def set_query_response(self, query_pattern, response):
        """Set response for queries matching a pattern."""
        self._query_responses[query_pattern] = response
    
    def set_query_function(self, func):
        """Set a function to handle all queries."""
        self._query_function = func
    
    def execute_query(self, query, params=None):
        """Execute a query and return mocked response."""
        # Check if we have a query function
        if hasattr(self, '_query_function'):
            return self._query_function(query, params)
        
        # Check for pattern matches
        for pattern, response in self._query_responses.items():
            if pattern in query:
                return response
        
        # Return default
        return self._default_response
    
    def get_connection(self):
        """Mock get_connection."""
        return Mock()
    
    def health_check(self):
        """Mock health check."""
        return True


# Create global mock database instance
mock_db = MockDatabase()


# Patch the database connection at module level
@pytest.fixture(autouse=True)
def setup_mock_db():
    """Setup mock database for all tests."""
    mock_db.reset()
    
    with patch('database.connection.get_db_connection', return_value=mock_db):
        with patch('api.auth.get_db_connection', return_value=mock_db):
            with patch('api.conversations.get_db_connection', return_value=mock_db):
                with patch('api.query.get_db_connection', return_value=mock_db):
                    yield mock_db


client = TestClient(app)


# ============================================================================
# Auth Endpoint Tests
# ============================================================================

@pytest.mark.unit
def test_select_user_valid(setup_mock_db):
    """Test user selection with valid user_id."""
    # Configure mock database to return user data
    setup_mock_db.set_query_response(
        "SELECT id, username, display_name FROM users",
        [{'id': 1, 'username': 'harry', 'display_name': 'Harry'}]
    )
    
    # Make request
    response = client.post("/auth/select", json={"user_id": 1})
    
    # Verify response
    assert response.status_code == 200
    data = response.json()
    assert data['user_id'] == 1
    assert data['username'] == 'harry'
    assert data['display_name'] == 'Harry'
    assert 'session_id' in data


@pytest.mark.unit
def test_select_user_invalid_id():
    """Test user selection with invalid user_id."""
    with patch('api.auth.get_user_service') as mock_service:
        # Setup mock to raise InvalidUserError
        mock_user_service = Mock()
        mock_user_service.create_session.side_effect = InvalidUserError(99)
        mock_service.return_value = mock_user_service
        
        # Make request
        response = client.post("/auth/select", json={"user_id": 99})
        
        # Verify error response
        assert response.status_code == 400
        assert "Invalid user_id: 99" in response.json()['detail']


@pytest.mark.unit
def test_logout_success(setup_mock_db):
    """Test successful logout."""
    # Configure mock database to return user data
    setup_mock_db.set_query_response(
        "SELECT id, username, display_name FROM users",
        [{'id': 1, 'username': 'harry', 'display_name': 'Harry'}]
    )
    
    # First create a session by calling select
    select_response = client.post("/auth/select", json={"user_id": 1})
    assert select_response.status_code == 200
    session_id = select_response.json()['session_id']
    
    # Now logout
    response = client.post(f"/auth/logout?session_id={session_id}")
    
    # Verify response
    assert response.status_code == 200
    data = response.json()
    assert data['message'] == "Logged out successfully"


@pytest.mark.unit
def test_logout_session_not_found():
    """Test logout with non-existent session."""
    with patch('api.auth.get_user_service') as mock_service:
        # Setup mock
        mock_user_service = Mock()
        mock_user_service.terminate_session.return_value = False
        mock_service.return_value = mock_user_service
        
        session_id = str(uuid4())
        
        # Make request
        response = client.post(f"/auth/logout?session_id={session_id}")
        
        # Verify error response
        assert response.status_code == 404
        assert "Session not found" in response.json()['detail']


# ============================================================================
# Conversations Endpoint Tests
# ============================================================================

@pytest.mark.unit
def test_list_conversations():
    """Test listing conversations for a user."""
    with patch('services.conversation_manager.DatabaseConnection') as mock_db_class:
        # Setup mock database to return conversation data
        mock_db_instance = Mock()
        conv_id = uuid4()
        now = datetime.now()
        mock_db_instance.execute_query.return_value = [
            {
                'id': conv_id,
                'user_id': 1,
                'created_at': now,
                'updated_at': now,
                'title': "Test Conversation",
                'first_message_preview': "Hello world",
                'message_count': 2
            }
        ]
        mock_db_class.return_value = mock_db_instance
        
        with patch('api.conversations.get_db_connection', return_value=mock_db_instance):
            # Make request
            response = client.get("/conversations?user_id=1")
            
            # Verify response
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 1
            assert data[0]['user_id'] == 1
            assert data[0]['title'] == "Test Conversation"
            assert data[0]['message_count'] == 2


@pytest.mark.unit
def test_list_conversations_invalid_user():
    """Test listing conversations with invalid user_id."""
    response = client.get("/conversations?user_id=99")
    
    # Verify error response
    assert response.status_code == 400
    assert "Invalid user_id" in response.json()['detail']


@pytest.mark.unit
def test_create_conversation():
    """Test creating a new conversation."""
    with patch('api.conversations.get_conversation_manager') as mock_manager:
        # Setup mock
        mock_conv_manager = Mock()
        conv_id = uuid4()
        mock_conv_manager.create_conversation.return_value = conv_id
        mock_manager.return_value = mock_conv_manager
        
        # Make request
        response = client.post(
            "/conversations",
            json={"user_id": 1, "title": "New Chat"}
        )
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert data['user_id'] == 1
        assert 'conversation_id' in data
        assert 'created_at' in data


@pytest.mark.unit
def test_get_conversation_history():
    """Test getting conversation history."""
    with patch('services.conversation_manager.DatabaseConnection') as mock_db_class:
        # Setup mock database
        mock_db_instance = Mock()
        conv_id = uuid4()
        msg_id = uuid4()
        now = datetime.now()
        
        # Mock execute_query to return different results based on the query
        def mock_execute_query(query, params=None):
            # Ownership verification query
            if "SELECT user_id" in query:
                return [{'user_id': 1}]
            # Message history query
            elif "SELECT id, conversation_id, role" in query:
                return [
                    {
                        'id': msg_id,
                        'conversation_id': conv_id,
                        'role': 'user',
                        'content': 'Hello',
                        'timestamp': now,
                        'sources': None
                    }
                ]
            return []
        
        mock_db_instance.execute_query.side_effect = mock_execute_query
        mock_db_class.return_value = mock_db_instance
        
        with patch('api.conversations.get_db_connection', return_value=mock_db_instance):
            # Make request
            response = client.get(f"/conversations/{conv_id}?user_id=1")
            
            # Verify response
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 1
            assert data[0]['role'] == 'user'
            assert data[0]['content'] == 'Hello'


@pytest.mark.unit
def test_get_conversation_history_unauthorized():
    """Test getting conversation history for another user's conversation."""
    with patch('api.conversations.get_conversation_manager') as mock_manager:
        # Setup mock to raise UnauthorizedError
        mock_conv_manager = Mock()
        conv_id = uuid4()
        mock_conv_manager.get_conversation_history.side_effect = UnauthorizedError(2, conv_id)
        mock_manager.return_value = mock_conv_manager
        
        # Make request
        response = client.get(f"/conversations/{conv_id}?user_id=2")
        
        # Verify error response
        assert response.status_code == 403
        assert "not authorized" in response.json()['detail']


@pytest.mark.unit
def test_delete_conversation():
    """Test deleting a conversation."""
    with patch('services.conversation_manager.DatabaseConnection') as mock_db_class:
        # Setup mock database
        mock_db_instance = Mock()
        conv_id = uuid4()
        
        # Mock execute_query to return different results based on the query
        def mock_execute_query(query, params=None):
            # Ownership verification query
            if "SELECT user_id" in query:
                return [{'user_id': 1}]
            # Delete query
            elif "DELETE FROM conversations" in query:
                return []
            return []
        
        mock_db_instance.execute_query.side_effect = mock_execute_query
        mock_db_class.return_value = mock_db_instance
        
        with patch('api.conversations.get_db_connection', return_value=mock_db_instance):
            # Make request
            response = client.delete(f"/conversations/{conv_id}?user_id=1")
            
            # Verify response
            assert response.status_code == 200
            data = response.json()
            assert "deleted successfully" in data['message']


@pytest.mark.unit
def test_delete_conversation_unauthorized():
    """Test deleting another user's conversation."""
    with patch('api.conversations.get_conversation_manager') as mock_manager:
        # Setup mock to raise UnauthorizedError
        mock_conv_manager = Mock()
        conv_id = uuid4()
        mock_conv_manager.delete_conversation.side_effect = UnauthorizedError(2, conv_id)
        mock_manager.return_value = mock_conv_manager
        
        # Make request
        response = client.delete(f"/conversations/{conv_id}?user_id=2")
        
        # Verify error response
        assert response.status_code == 403
        assert "not authorized" in response.json()['detail']


# ============================================================================
# Query Endpoint Tests
# ============================================================================

@pytest.mark.unit
def test_submit_query_success():
    """Test successful query submission."""
    with patch('services.conversation_manager.DatabaseConnection') as mock_db_class:
        with patch('services.user_service.DatabaseConnection') as mock_user_db_class:
            with patch('services.rag_engine.RAGEngine') as mock_rag_class:
                with patch('services.chatbot_service.OllamaClient') as mock_ollama_class:
                    # Setup mock database for conversation ownership
                    mock_db_instance = Mock()
                    conv_id = uuid4()
                    doc_id = uuid4()
                    now = datetime.now()
                    
                    # Mock execute_query to return different results based on the query
                    def mock_execute_query(query, params=None):
                        # Ownership verification query
                        if "SELECT user_id" in query and "FROM conversations" in query:
                            return [{'user_id': 1}]
                        # User query
                        elif "SELECT id, username, display_name FROM users" in query:
                            return [{'id': 1, 'username': 'harry', 'display_name': 'Harry'}]
                        # Message history query
                        elif "SELECT id, conversation_id, role" in query:
                            return []
                        # Insert message query
                        elif "INSERT INTO messages" in query:
                            return [{'id': uuid4()}]
                        # Update conversation query
                        elif "UPDATE conversations" in query:
                            return []
                        return []
                    
                    mock_db_instance.execute_query.side_effect = mock_execute_query
                    mock_db_class.return_value = mock_db_instance
                    mock_user_db_class.return_value = mock_db_instance
                    
                    # Mock RAG engine
                    mock_rag = Mock()
                    mock_rag.retrieve_context.return_value = Mock(
                        chunks=[],
                        query_embedding=None,
                        retrieval_time=0.1,
                        user_id=1
                    )
                    mock_rag_class.return_value = mock_rag
                    
                    # Mock Ollama client
                    mock_ollama = Mock()
                    mock_ollama.generate_response.return_value = "This is the answer"
                    mock_ollama_class.return_value = mock_ollama
                    
                    with patch('api.query.get_db_connection', return_value=mock_db_instance):
                        with patch('services.chatbot_service.OllamaClient', return_value=mock_ollama):
                            # Make request
                            response = client.post(
                                "/query",
                                json={
                                    "query": "What is this about?",
                                    "user_id": 1,
                                    "conversation_id": str(conv_id),
                                    "top_k": 5
                                }
                            )
                            
                            # Verify response
                            assert response.status_code == 200
                            data = response.json()
                            assert 'response' in data
                            assert 'answer' in data['response']


@pytest.mark.unit
def test_submit_query_empty():
    """Test query submission with empty query."""
    with patch('api.query.get_chatbot_service') as mock_service:
        # Setup mock to raise ValidationError
        mock_chatbot = Mock()
        mock_chatbot.handle_query.side_effect = ValidationError("Query cannot be empty")
        mock_service.return_value = mock_chatbot
        
        conv_id = uuid4()
        
        # Make request
        response = client.post(
            "/query",
            json={
                "query": "",
                "user_id": 1,
                "conversation_id": str(conv_id)
            }
        )
        
        # Verify error response
        assert response.status_code == 400
        assert "Query cannot be empty" in response.json()['detail']


@pytest.mark.unit
def test_submit_query_invalid_user():
    """Test query submission with invalid user_id."""
    with patch('api.query.get_chatbot_service') as mock_service:
        # Setup mock to raise InvalidUserError
        mock_chatbot = Mock()
        mock_chatbot.handle_query.side_effect = InvalidUserError(99)
        mock_service.return_value = mock_chatbot
        
        conv_id = uuid4()
        
        # Make request
        response = client.post(
            "/query",
            json={
                "query": "Test query",
                "user_id": 99,
                "conversation_id": str(conv_id)
            }
        )
        
        # Verify error response
        assert response.status_code == 400
        assert "Invalid user_id" in response.json()['detail']


@pytest.mark.unit
def test_submit_query_unauthorized():
    """Test query submission for another user's conversation."""
    with patch('api.query.get_chatbot_service') as mock_service:
        # Setup mock to raise UnauthorizedError
        mock_chatbot = Mock()
        conv_id = uuid4()
        mock_chatbot.handle_query.side_effect = UnauthorizedError(2, conv_id)
        mock_service.return_value = mock_chatbot
        
        # Make request
        response = client.post(
            "/query",
            json={
                "query": "Test query",
                "user_id": 2,
                "conversation_id": str(conv_id)
            }
        )
        
        # Verify error response
        assert response.status_code == 403
        assert "not authorized" in response.json()['detail']


@pytest.mark.unit
def test_submit_query_service_unavailable():
    """Test query submission when Ollama service is down."""
    with patch('services.conversation_manager.DatabaseConnection') as mock_db_class:
        with patch('services.user_service.DatabaseConnection') as mock_user_db_class:
            with patch('services.rag_engine.RAGEngine') as mock_rag_class:
                with patch('services.chatbot_service.OllamaClient') as mock_ollama_class:
                    # Setup mock database for conversation ownership
                    mock_db_instance = Mock()
                    conv_id = uuid4()
                    
                    # Mock execute_query to return different results based on the query
                    def mock_execute_query(query, params=None):
                        # Ownership verification query
                        if "SELECT user_id" in query and "FROM conversations" in query:
                            return [{'user_id': 1}]
                        # User query
                        elif "SELECT id, username, display_name FROM users" in query:
                            return [{'id': 1, 'username': 'harry', 'display_name': 'Harry'}]
                        # Message history query
                        elif "SELECT id, conversation_id, role" in query:
                            return []
                        return []
                    
                    mock_db_instance.execute_query.side_effect = mock_execute_query
                    mock_db_class.return_value = mock_db_instance
                    mock_user_db_class.return_value = mock_db_instance
                    
                    # Mock RAG engine
                    mock_rag = Mock()
                    mock_rag.retrieve_context.return_value = Mock(
                        chunks=[],
                        query_embedding=None,
                        retrieval_time=0.1,
                        user_id=1
                    )
                    mock_rag_class.return_value = mock_rag
                    
                    # Mock Ollama client to raise ServiceUnavailableError
                    mock_ollama = Mock()
                    mock_ollama.generate_response.side_effect = ServiceUnavailableError(
                        "Ollama service is currently unavailable"
                    )
                    mock_ollama_class.return_value = mock_ollama
                    
                    with patch('api.query.get_db_connection', return_value=mock_db_instance):
                        with patch('services.chatbot_service.OllamaClient', return_value=mock_ollama):
                            # Make request
                            response = client.post(
                                "/query",
                                json={
                                    "query": "Test query",
                                    "user_id": 1,
                                    "conversation_id": str(conv_id)
                                }
                            )
                            
                            # Verify error response
                            assert response.status_code == 503
                            assert "unavailable" in response.json()['detail']


# ============================================================================
# User Isolation Tests
# ============================================================================

@pytest.mark.unit
def test_user_cannot_access_other_user_conversation():
    """Test that user 1 cannot access user 2's conversation."""
    with patch('api.conversations.get_conversation_manager') as mock_manager:
        # Setup mock
        mock_conv_manager = Mock()
        conv_id = uuid4()
        mock_conv_manager.get_conversation_history.side_effect = UnauthorizedError(1, conv_id)
        mock_manager.return_value = mock_conv_manager
        
        # User 1 tries to access user 2's conversation
        response = client.get(f"/conversations/{conv_id}?user_id=1")
        
        # Verify error response
        assert response.status_code == 403
        assert "not authorized" in response.json()['detail']


@pytest.mark.unit
def test_user_cannot_delete_other_user_conversation():
    """Test that user 1 cannot delete user 2's conversation."""
    with patch('api.conversations.get_conversation_manager') as mock_manager:
        # Setup mock
        mock_conv_manager = Mock()
        conv_id = uuid4()
        mock_conv_manager.delete_conversation.side_effect = UnauthorizedError(1, conv_id)
        mock_manager.return_value = mock_conv_manager
        
        # User 1 tries to delete user 2's conversation
        response = client.delete(f"/conversations/{conv_id}?user_id=1")
        
        # Verify error response
        assert response.status_code == 403
        assert "not authorized" in response.json()['detail']


@pytest.mark.unit
def test_user_cannot_query_other_user_conversation():
    """Test that user 1 cannot query in user 2's conversation."""
    with patch('api.query.get_chatbot_service') as mock_service:
        # Setup mock
        mock_chatbot = Mock()
        conv_id = uuid4()
        mock_chatbot.handle_query.side_effect = UnauthorizedError(1, conv_id)
        mock_service.return_value = mock_chatbot
        
        # User 1 tries to query in user 2's conversation
        response = client.post(
            "/query",
            json={
                "query": "Test query",
                "user_id": 1,
                "conversation_id": str(conv_id)
            }
        )
        
        # Verify error response
        assert response.status_code == 403
        assert "not authorized" in response.json()['detail']
