"""Unit tests for user management."""
import pytest
from uuid import UUID
from datetime import datetime
from unittest.mock import Mock

from models.user import User, UserSession, InvalidUserError, validate_user_id
from services.user_service import UserService
from database.connection import DatabaseConnection


@pytest.mark.unit
class TestUserValidation:
    """Tests for user ID validation."""
    
    def test_validate_user_id_accepts_1(self):
        """Test that user validation accepts ID 1."""
        validate_user_id(1)  # Should not raise
    
    def test_validate_user_id_accepts_2(self):
        """Test that user validation accepts ID 2."""
        validate_user_id(2)  # Should not raise
    
    def test_validate_user_id_accepts_3(self):
        """Test that user validation accepts ID 3."""
        validate_user_id(3)  # Should not raise
    
    def test_validate_user_id_rejects_0(self):
        """Test that user validation rejects ID 0."""
        with pytest.raises(InvalidUserError) as exc_info:
            validate_user_id(0)
        assert exc_info.value.user_id == 0
        assert "Invalid user_id: 0" in str(exc_info.value)
        assert "Must be 1 (harry), 2 (ryan), or 3 (mom)" in str(exc_info.value)
    
    def test_validate_user_id_rejects_4(self):
        """Test that user validation rejects ID 4."""
        with pytest.raises(InvalidUserError) as exc_info:
            validate_user_id(4)
        assert exc_info.value.user_id == 4
    
    def test_validate_user_id_rejects_99(self):
        """Test that user validation rejects ID 99."""
        with pytest.raises(InvalidUserError) as exc_info:
            validate_user_id(99)
        assert exc_info.value.user_id == 99
    
    def test_validate_user_id_rejects_negative(self):
        """Test that user validation rejects negative ID."""
        with pytest.raises(InvalidUserError) as exc_info:
            validate_user_id(-1)
        assert exc_info.value.user_id == -1


@pytest.mark.unit
class TestInvalidUserError:
    """Tests for InvalidUserError exception."""
    
    def test_invalid_user_error_message(self):
        """Test InvalidUserError exception message format."""
        error = InvalidUserError(99)
        assert error.user_id == 99
        assert "Invalid user_id: 99" in str(error)
        assert "Must be 1 (harry), 2 (ryan), or 3 (mom)" in str(error)
    
    def test_invalid_user_error_is_exception(self):
        """Test that InvalidUserError is an Exception."""
        error = InvalidUserError(5)
        assert isinstance(error, Exception)


@pytest.mark.unit
class TestUserModel:
    """Tests for User dataclass."""
    
    def test_user_creation(self):
        """Test creating a User instance."""
        user = User(id=1, username='harry', display_name='Harry')
        assert user.id == 1
        assert user.username == 'harry'
        assert user.display_name == 'Harry'
    
    def test_user_dataclass_fields(self):
        """Test that User has required fields."""
        user = User(id=2, username='ryan', display_name='Ryan')
        assert hasattr(user, 'id')
        assert hasattr(user, 'username')
        assert hasattr(user, 'display_name')


@pytest.mark.unit
class TestUserSessionModel:
    """Tests for UserSession dataclass."""
    
    def test_user_session_creation(self):
        """Test creating a UserSession instance."""
        from uuid import uuid4
        session_id = uuid4()
        created_at = datetime.now()
        
        session = UserSession(
            session_id=session_id,
            user_id=1,
            created_at=created_at
        )
        
        assert session.session_id == session_id
        assert session.user_id == 1
        assert session.created_at == created_at
    
    def test_user_session_dataclass_fields(self):
        """Test that UserSession has required fields."""
        from uuid import uuid4
        session = UserSession(
            session_id=uuid4(),
            user_id=2,
            created_at=datetime.now()
        )
        
        assert hasattr(session, 'session_id')
        assert hasattr(session, 'user_id')
        assert hasattr(session, 'created_at')


@pytest.mark.integration
class TestUserServiceWithMockDB:
    """Tests for UserService with mocked database."""
    
    @pytest.fixture
    def mock_db(self):
        """Create a mock database connection."""
        mock = Mock(spec=DatabaseConnection)
        return mock
    
    @pytest.fixture
    def user_service(self, mock_db):
        """Create a UserService instance with mock database."""
        return UserService(mock_db)
    
    def test_get_user_valid_id(self, user_service, mock_db):
        """Test getting a user with valid ID."""
        mock_db.execute_query.return_value = [
            {'id': 1, 'username': 'harry', 'display_name': 'Harry'}
        ]
        
        user = user_service.get_user(1)
        
        assert user is not None
        assert user.id == 1
        assert user.username == 'harry'
        assert user.display_name == 'Harry'
        mock_db.execute_query.assert_called_once()
    
    def test_get_user_invalid_id_raises_error(self, user_service, mock_db):
        """Test that getting user with invalid ID raises InvalidUserError."""
        with pytest.raises(InvalidUserError):
            user_service.get_user(99)
        
        # Should not call database for invalid ID
        mock_db.execute_query.assert_not_called()
    
    def test_get_all_users(self, user_service, mock_db):
        """Test getting all users."""
        mock_db.execute_query.return_value = [
            {'id': 1, 'username': 'harry', 'display_name': 'Harry'},
            {'id': 2, 'username': 'ryan', 'display_name': 'Ryan'},
            {'id': 3, 'username': 'mom', 'display_name': 'Mom'}
        ]
        
        users = user_service.get_all_users()
        
        assert len(users) == 3
        assert users[0].username == 'harry'
        assert users[1].username == 'ryan'
        assert users[2].username == 'mom'
    
    def test_create_session_valid_user(self, user_service, mock_db):
        """Test creating a session for valid user."""
        mock_db.execute_query.return_value = [
            {'id': 1, 'username': 'harry', 'display_name': 'Harry'}
        ]
        
        session = user_service.create_session(1)
        
        assert session is not None
        assert isinstance(session.session_id, UUID)
        assert session.user_id == 1
        assert isinstance(session.created_at, datetime)
    
    def test_create_session_invalid_user_raises_error(self, user_service, mock_db):
        """Test that creating session with invalid user ID raises error."""
        with pytest.raises(InvalidUserError):
            user_service.create_session(99)
    
    def test_get_session(self, user_service, mock_db):
        """Test getting a session by ID."""
        mock_db.execute_query.return_value = [
            {'id': 1, 'username': 'harry', 'display_name': 'Harry'}
        ]
        
        # Create session
        session = user_service.create_session(1)
        session_id = session.session_id
        
        # Get session
        retrieved_session = user_service.get_session(session_id)
        
        assert retrieved_session is not None
        assert retrieved_session.session_id == session_id
        assert retrieved_session.user_id == 1
    
    def test_get_session_nonexistent(self, user_service):
        """Test getting a nonexistent session returns None."""
        from uuid import uuid4
        fake_session_id = uuid4()
        
        session = user_service.get_session(fake_session_id)
        
        assert session is None
    
    def test_terminate_session(self, user_service, mock_db):
        """Test terminating a session."""
        mock_db.execute_query.return_value = [
            {'id': 1, 'username': 'harry', 'display_name': 'Harry'}
        ]
        
        # Create session
        session = user_service.create_session(1)
        session_id = session.session_id
        
        # Terminate session
        result = user_service.terminate_session(session_id)
        
        assert result is True
        
        # Verify session is gone
        assert user_service.get_session(session_id) is None
    
    def test_terminate_nonexistent_session(self, user_service):
        """Test terminating a nonexistent session returns False."""
        from uuid import uuid4
        fake_session_id = uuid4()
        
        result = user_service.terminate_session(fake_session_id)
        
        assert result is False
    
    def test_get_active_sessions(self, user_service, mock_db):
        """Test getting all active sessions."""
        mock_db.execute_query.return_value = [
            {'id': 1, 'username': 'harry', 'display_name': 'Harry'}
        ]
        
        # Create multiple sessions
        session1 = user_service.create_session(1)
        
        mock_db.execute_query.return_value = [
            {'id': 2, 'username': 'ryan', 'display_name': 'Ryan'}
        ]
        session2 = user_service.create_session(2)
        
        # Get active sessions
        active_sessions = user_service.get_active_sessions()
        
        assert len(active_sessions) == 2
        assert session1 in active_sessions
        assert session2 in active_sessions
    
    def test_session_storage_is_in_memory(self, user_service, mock_db):
        """Test that session storage is in-memory."""
        mock_db.execute_query.return_value = [
            {'id': 1, 'username': 'harry', 'display_name': 'Harry'}
        ]
        
        # Create session
        session = user_service.create_session(1)
        
        # Verify it's stored in the _sessions dict
        assert session.session_id in user_service._sessions
        assert user_service._sessions[session.session_id] == session
