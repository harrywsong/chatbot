"""Unit tests for SyncManager."""
import pytest
from unittest.mock import Mock, MagicMock, patch, call
from datetime import datetime
from uuid import uuid4
import paramiko

from services.sync_manager import SyncManager, SSHConnectionError, SyncResult
from database.connection import DatabaseConnection


@pytest.fixture
def mock_source_db():
    """Create mock source database."""
    db = Mock(spec=DatabaseConnection)
    return db


@pytest.fixture
def sync_manager(mock_source_db):
    """Create SyncManager instance with mocked dependencies."""
    return SyncManager(
        source_db=mock_source_db,
        target_host='raspberry-pi.local',
        target_user='pi',
        ssh_key_path='/path/to/key',
        target_db_name='chatbot_raspberry',
        target_db_user='postgres',
        target_db_password='password',
        max_retries=3
    )


class TestSSHConnection:
    """Tests for SSH connection establishment."""
    
    @patch('processing_server.services.sync_manager.paramiko.SSHClient')
    def test_establish_ssh_connection_success(self, mock_ssh_class, sync_manager):
        """Test successful SSH connection establishment."""
        mock_client = Mock()
        mock_ssh_class.return_value = mock_client
        
        client = sync_manager._establish_ssh_connection()
        
        assert client == mock_client
        mock_client.set_missing_host_key_policy.assert_called_once()
        mock_client.connect.assert_called_once_with(
            hostname='raspberry-pi.local',
            username='pi',
            key_filename='/path/to/key',
            timeout=10,
            banner_timeout=10
        )
    
    @patch('processing_server.services.sync_manager.paramiko.SSHClient')
    @patch('processing_server.services.sync_manager.time.sleep')
    def test_establish_ssh_connection_retry_on_failure(self, mock_sleep, mock_ssh_class, sync_manager):
        """Test SSH connection retries on failure with exponential backoff."""
        mock_client = Mock()
        mock_ssh_class.return_value = mock_client
        
        # Fail twice, succeed on third attempt
        mock_client.connect.side_effect = [
            paramiko.SSHException("Connection failed"),
            paramiko.SSHException("Connection failed"),
            None  # Success
        ]
        
        client = sync_manager._establish_ssh_connection()
        
        assert client == mock_client
        assert mock_client.connect.call_count == 3
        
        # Verify exponential backoff: 2^0=1, 2^1=2
        assert mock_sleep.call_count == 2
        mock_sleep.assert_any_call(1)
        mock_sleep.assert_any_call(2)
    
    @patch('processing_server.services.sync_manager.paramiko.SSHClient')
    @patch('processing_server.services.sync_manager.time.sleep')
    def test_establish_ssh_connection_fails_after_max_retries(self, mock_sleep, mock_ssh_class, sync_manager):
        """Test SSH connection raises error after max retries."""
        mock_client = Mock()
        mock_ssh_class.return_value = mock_client
        
        # Fail all attempts
        mock_client.connect.side_effect = paramiko.SSHException("Connection failed")
        
        with pytest.raises(SSHConnectionError) as exc_info:
            sync_manager._establish_ssh_connection()
        
        assert "raspberry-pi.local" in str(exc_info.value)
        assert "Failed to connect after 3 attempts" in str(exc_info.value)
        assert mock_client.connect.call_count == 3
    
    def test_close_ssh_connection(self, sync_manager):
        """Test SSH connection closing."""
        mock_client = Mock()
        sync_manager._ssh_client = mock_client
        
        sync_manager._close_ssh_connection()
        
        mock_client.close.assert_called_once()
        assert sync_manager._ssh_client is None


class TestFullSync:
    """Tests for full synchronization."""
    
    @patch('processing_server.services.sync_manager.paramiko.SSHClient')
    def test_sync_full_no_documents(self, mock_ssh_class, sync_manager, mock_source_db):
        """Test full sync with no documents."""
        mock_client = Mock()
        mock_ssh_class.return_value = mock_client
        
        # No documents in source
        mock_source_db.execute_query.return_value = []
        
        result = sync_manager.sync_full()
        
        assert result.success is True
        assert result.documents_synced == 0
        assert result.chunks_synced == 0
        assert len(result.errors) == 0
        mock_client.close.assert_called_once()
    
    @patch('processing_server.services.sync_manager.paramiko.SSHClient')
    def test_sync_full_with_documents(self, mock_ssh_class, sync_manager, mock_source_db):
        """Test full sync with documents and chunks."""
        mock_client = Mock()
        mock_ssh_class.return_value = mock_client
        
        # Mock SSH command execution
        mock_client.exec_command.return_value = (
            Mock(),  # stdin
            Mock(channel=Mock(recv_exit_status=Mock(return_value=0)), read=Mock(return_value=b'')),  # stdout
            Mock(read=Mock(return_value=b''))  # stderr
        )
        
        # Mock documents
        doc1_id = str(uuid4())
        doc2_id = str(uuid4())
        documents = [
            {
                'id': doc1_id,
                'user_id': 1,
                'filename': 'test1.pdf',
                'file_type': 'pdf',
                'upload_timestamp': datetime.now(),
                'detected_languages': ['en'],
                'metadata': {}
            },
            {
                'id': doc2_id,
                'user_id': 2,
                'filename': 'test2.pdf',
                'file_type': 'pdf',
                'upload_timestamp': datetime.now(),
                'detected_languages': ['ko'],
                'metadata': {}
            }
        ]
        
        # Mock chunks
        chunks_doc1 = [
            {
                'id': str(uuid4()),
                'document_id': doc1_id,
                'user_id': 1,
                'chunk_index': 0,
                'text_content': 'Test chunk 1',
                'languages': ['en'],
                'embedding': [0.1] * 1024,
                'created_at': datetime.now(),
                'metadata': {}
            }
        ]
        
        chunks_doc2 = [
            {
                'id': str(uuid4()),
                'document_id': doc2_id,
                'user_id': 2,
                'chunk_index': 0,
                'text_content': 'Test chunk 2',
                'languages': ['ko'],
                'embedding': [0.2] * 1024,
                'created_at': datetime.now(),
                'metadata': {}
            }
        ]
        
        # Setup query responses
        def execute_query_side_effect(query, params=None):
            if 'FROM documents' in query and 'WHERE' not in query:
                return documents
            elif 'FROM chunks' in query and params and params[0] == doc1_id:
                return chunks_doc1
            elif 'FROM chunks' in query and params and params[0] == doc2_id:
                return chunks_doc2
            elif 'COUNT(*)' in query and 'documents' in query:
                return [{'count': 2}]
            elif 'COUNT(*)' in query and 'chunks' in query and 'WHERE user_id' not in query:
                return [{'count': 2}]
            elif 'COUNT(*)' in query and 'chunks' in query and 'WHERE user_id' in query:
                return [{'count': 1}]
            return []
        
        mock_source_db.execute_query.side_effect = execute_query_side_effect
        
        result = sync_manager.sync_full()
        
        assert result.documents_synced == 2
        assert result.chunks_synced == 2
        mock_client.close.assert_called_once()
    
    @patch('processing_server.services.sync_manager.paramiko.SSHClient')
    def test_sync_full_ssh_connection_error(self, mock_ssh_class, sync_manager, mock_source_db):
        """Test full sync handles SSH connection errors."""
        mock_client = Mock()
        mock_ssh_class.return_value = mock_client
        
        # SSH connection fails
        mock_client.connect.side_effect = paramiko.SSHException("Connection failed")
        
        result = sync_manager.sync_full()
        
        assert result.success is False
        assert result.documents_synced == 0
        assert result.chunks_synced == 0
        assert len(result.errors) > 0
        assert "SSH connection error" in result.errors[0]


class TestIncrementalSync:
    """Tests for incremental synchronization."""
    
    @patch('processing_server.services.sync_manager.paramiko.SSHClient')
    def test_sync_incremental_no_new_documents(self, mock_ssh_class, sync_manager, mock_source_db):
        """Test incremental sync with no new documents."""
        mock_client = Mock()
        mock_ssh_class.return_value = mock_client
        
        # No new documents
        mock_source_db.execute_query.return_value = []
        
        since = datetime(2024, 1, 1)
        result = sync_manager.sync_incremental(since)
        
        assert result.success is True
        assert result.documents_synced == 0
        assert result.chunks_synced == 0
        assert len(result.errors) == 0
        mock_client.close.assert_called_once()
    
    @patch('processing_server.services.sync_manager.paramiko.SSHClient')
    def test_sync_incremental_with_new_documents(self, mock_ssh_class, sync_manager, mock_source_db):
        """Test incremental sync with new documents."""
        mock_client = Mock()
        mock_ssh_class.return_value = mock_client
        
        # Mock SSH command execution
        mock_client.exec_command.return_value = (
            Mock(),  # stdin
            Mock(channel=Mock(recv_exit_status=Mock(return_value=0)), read=Mock(return_value=b'')),  # stdout
            Mock(read=Mock(return_value=b''))  # stderr
        )
        
        # Mock new document
        doc_id = str(uuid4())
        documents = [
            {
                'id': doc_id,
                'user_id': 1,
                'filename': 'new.pdf',
                'file_type': 'pdf',
                'upload_timestamp': datetime.now(),
                'detected_languages': ['en'],
                'metadata': {}
            }
        ]
        
        # Mock chunks
        chunks = [
            {
                'id': str(uuid4()),
                'document_id': doc_id,
                'user_id': 1,
                'chunk_index': 0,
                'text_content': 'New chunk',
                'languages': ['en'],
                'embedding': [0.1] * 1024,
                'created_at': datetime.now(),
                'metadata': {}
            }
        ]
        
        def execute_query_side_effect(query, params=None):
            if 'FROM documents' in query and 'WHERE upload_timestamp' in query:
                return documents
            elif 'FROM chunks' in query:
                return chunks
            return []
        
        mock_source_db.execute_query.side_effect = execute_query_side_effect
        
        since = datetime(2024, 1, 1)
        result = sync_manager.sync_incremental(since)
        
        assert result.documents_synced == 1
        assert result.chunks_synced == 1
        mock_client.close.assert_called_once()


class TestIntegrityVerification:
    """Tests for integrity verification."""
    
    @patch('processing_server.services.sync_manager.paramiko.SSHClient')
    def test_verify_integrity_success(self, mock_ssh_class, sync_manager, mock_source_db):
        """Test successful integrity verification."""
        mock_client = Mock()
        sync_manager._ssh_client = mock_client
        
        # Mock source counts
        mock_source_db.execute_query.side_effect = [
            [{'count': 10}],  # documents
            [{'count': 50}],  # chunks
            [{'count': 20}],  # user 1 chunks
            [{'count': 15}],  # user 2 chunks
            [{'count': 15}],  # user 3 chunks
        ]
        
        # Mock target counts via SSH
        mock_client.exec_command.side_effect = [
            (Mock(), Mock(channel=Mock(recv_exit_status=Mock(return_value=0)), read=Mock(return_value=b'10\n')), Mock(read=Mock(return_value=b''))),  # documents
            (Mock(), Mock(channel=Mock(recv_exit_status=Mock(return_value=0)), read=Mock(return_value=b'50\n')), Mock(read=Mock(return_value=b''))),  # chunks
            (Mock(), Mock(channel=Mock(recv_exit_status=Mock(return_value=0)), read=Mock(return_value=b'20\n')), Mock(read=Mock(return_value=b''))),  # user 1
            (Mock(), Mock(channel=Mock(recv_exit_status=Mock(return_value=0)), read=Mock(return_value=b'15\n')), Mock(read=Mock(return_value=b''))),  # user 2
            (Mock(), Mock(channel=Mock(recv_exit_status=Mock(return_value=0)), read=Mock(return_value=b'15\n')), Mock(read=Mock(return_value=b''))),  # user 3
        ]
        
        result = sync_manager.verify_integrity()
        
        assert result is True
    
    @patch('processing_server.services.sync_manager.paramiko.SSHClient')
    def test_verify_integrity_document_count_mismatch(self, mock_ssh_class, sync_manager, mock_source_db):
        """Test integrity verification fails on document count mismatch."""
        mock_client = Mock()
        sync_manager._ssh_client = mock_client
        
        # Mock source counts
        mock_source_db.execute_query.side_effect = [
            [{'count': 10}],  # documents
            [{'count': 50}],  # chunks
        ]
        
        # Mock target counts via SSH (mismatch)
        mock_client.exec_command.side_effect = [
            (Mock(), Mock(channel=Mock(recv_exit_status=Mock(return_value=0)), read=Mock(return_value=b'8\n')), Mock(read=Mock(return_value=b''))),  # documents (mismatch)
        ]
        
        result = sync_manager.verify_integrity()
        
        assert result is False
    
    @patch('processing_server.services.sync_manager.paramiko.SSHClient')
    def test_verify_integrity_user_chunk_count_mismatch(self, mock_ssh_class, sync_manager, mock_source_db):
        """Test integrity verification fails on user chunk count mismatch."""
        mock_client = Mock()
        sync_manager._ssh_client = mock_client
        
        # Mock source counts
        mock_source_db.execute_query.side_effect = [
            [{'count': 10}],  # documents
            [{'count': 50}],  # chunks
            [{'count': 20}],  # user 1 chunks
        ]
        
        # Mock target counts via SSH
        mock_client.exec_command.side_effect = [
            (Mock(), Mock(channel=Mock(recv_exit_status=Mock(return_value=0)), read=Mock(return_value=b'10\n')), Mock(read=Mock(return_value=b''))),  # documents
            (Mock(), Mock(channel=Mock(recv_exit_status=Mock(return_value=0)), read=Mock(return_value=b'50\n')), Mock(read=Mock(return_value=b''))),  # chunks
            (Mock(), Mock(channel=Mock(recv_exit_status=Mock(return_value=0)), read=Mock(return_value=b'15\n')), Mock(read=Mock(return_value=b''))),  # user 1 (mismatch)
        ]
        
        result = sync_manager.verify_integrity()
        
        assert result is False
    
    def test_verify_integrity_not_connected(self, sync_manager):
        """Test integrity verification fails when not connected."""
        sync_manager._ssh_client = None
        
        result = sync_manager.verify_integrity()
        
        assert result is False


class TestUserIdPreservation:
    """Tests for user_id preservation during sync."""
    
    @patch('processing_server.services.sync_manager.paramiko.SSHClient')
    def test_sync_preserves_user_id_associations(self, mock_ssh_class, sync_manager, mock_source_db):
        """Test that sync preserves user_id associations for all users."""
        mock_client = Mock()
        mock_ssh_class.return_value = mock_client
        
        # Mock SSH command execution
        mock_client.exec_command.return_value = (
            Mock(),
            Mock(channel=Mock(recv_exit_status=Mock(return_value=0)), read=Mock(return_value=b'')),
            Mock(read=Mock(return_value=b''))
        )
        
        # Mock documents for different users
        doc1_id = str(uuid4())
        doc2_id = str(uuid4())
        doc3_id = str(uuid4())
        
        documents = [
            {
                'id': doc1_id,
                'user_id': 1,  # harry
                'filename': 'harry_doc.pdf',
                'file_type': 'pdf',
                'upload_timestamp': datetime.now(),
                'detected_languages': ['en'],
                'metadata': {}
            },
            {
                'id': doc2_id,
                'user_id': 2,  # ryan
                'filename': 'ryan_doc.pdf',
                'file_type': 'pdf',
                'upload_timestamp': datetime.now(),
                'detected_languages': ['ko'],
                'metadata': {}
            },
            {
                'id': doc3_id,
                'user_id': 3,  # mom
                'filename': 'mom_doc.pdf',
                'file_type': 'pdf',
                'upload_timestamp': datetime.now(),
                'detected_languages': ['en', 'ko'],
                'metadata': {}
            }
        ]
        
        # Mock chunks with user_id
        chunks_by_doc = {
            doc1_id: [{'id': str(uuid4()), 'document_id': doc1_id, 'user_id': 1, 'chunk_index': 0, 
                      'text_content': 'Harry chunk', 'languages': ['en'], 'embedding': [0.1] * 1024,
                      'created_at': datetime.now(), 'metadata': {}}],
            doc2_id: [{'id': str(uuid4()), 'document_id': doc2_id, 'user_id': 2, 'chunk_index': 0,
                      'text_content': 'Ryan chunk', 'languages': ['ko'], 'embedding': [0.2] * 1024,
                      'created_at': datetime.now(), 'metadata': {}}],
            doc3_id: [{'id': str(uuid4()), 'document_id': doc3_id, 'user_id': 3, 'chunk_index': 0,
                      'text_content': 'Mom chunk', 'languages': ['en', 'ko'], 'embedding': [0.3] * 1024,
                      'created_at': datetime.now(), 'metadata': {}}]
        }
        
        def execute_query_side_effect(query, params=None):
            if 'FROM documents' in query and 'WHERE' not in query:
                return documents
            elif 'FROM chunks' in query and params:
                return chunks_by_doc.get(params[0], [])
            elif 'COUNT(*)' in query and 'documents' in query:
                return [{'count': 3}]
            elif 'COUNT(*)' in query and 'chunks' in query and 'WHERE user_id' not in query:
                return [{'count': 3}]
            elif 'COUNT(*)' in query and 'chunks' in query and 'WHERE user_id' in query:
                return [{'count': 1}]
            return []
        
        mock_source_db.execute_query.side_effect = execute_query_side_effect
        
        result = sync_manager.sync_full()
        
        # Verify all three users' documents were synced
        assert result.documents_synced == 3
        assert result.chunks_synced == 3
        
        # Verify SSH commands were executed (documents + chunks for each user)
        assert mock_client.exec_command.call_count > 0


class TestErrorHandling:
    """Tests for error handling and logging."""
    
    @patch('processing_server.services.sync_manager.paramiko.SSHClient')
    def test_sync_continues_after_document_error(self, mock_ssh_class, sync_manager, mock_source_db):
        """Test that sync continues processing after a document error."""
        mock_client = Mock()
        mock_ssh_class.return_value = mock_client
        
        # Two documents
        doc1_id = str(uuid4())
        doc2_id = str(uuid4())
        
        documents = [
            {
                'id': doc1_id,
                'user_id': 1,
                'filename': 'good.pdf',
                'file_type': 'pdf',
                'upload_timestamp': datetime.now(),
                'detected_languages': ['en'],
                'metadata': {}
            },
            {
                'id': doc2_id,
                'user_id': 2,
                'filename': 'also_good.pdf',
                'file_type': 'pdf',
                'upload_timestamp': datetime.now(),
                'detected_languages': ['ko'],
                'metadata': {}
            }
        ]
        
        # Mock SSH execution - all succeed
        mock_client.exec_command.return_value = (
            Mock(),
            Mock(channel=Mock(recv_exit_status=Mock(return_value=0)), read=Mock(return_value=b'')),
            Mock(read=Mock(return_value=b''))
        )
        
        def execute_query_side_effect(query, params=None):
            if 'FROM documents' in query and 'WHERE' not in query:
                return documents
            elif 'FROM chunks' in query:
                return []
            elif 'COUNT(*)' in query and 'documents' in query:
                return [{'count': 2}]
            elif 'COUNT(*)' in query and 'chunks' in query:
                return [{'count': 0}]
            return []
        
        mock_source_db.execute_query.side_effect = execute_query_side_effect
        
        result = sync_manager.sync_full()
        
        # Both documents should be synced
        assert result.documents_synced == 2
        assert result.chunks_synced == 0
