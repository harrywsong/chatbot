"""Tests for document upload endpoint."""
import pytest
from fastapi.testclient import TestClient
import os
import sys
import io
from unittest.mock import Mock, patch, MagicMock
from uuid import uuid4
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Set environment variable before importing main
os.environ['PROCESSING_SERVER'] = 'true'
os.environ['DB_HOST'] = 'localhost'
os.environ['DB_NAME'] = 'test_db'

from main import app
from services.document_processor import ProcessingResult, DocumentMetadata, Chunk

client = TestClient(app)


@pytest.mark.unit
def test_upload_endpoint_exists():
    """Test that upload endpoint exists."""
    # Create a simple text file
    file_content = b"Test content"
    files = {"file": ("test.txt", io.BytesIO(file_content), "text/plain")}
    data = {"user_id": 1}
    
    # This will fail without mocking, but we're just checking the endpoint exists
    response = client.post("/upload", files=files, data=data)
    # Should not be 404 (endpoint exists)
    assert response.status_code != 404


@pytest.mark.unit
@patch.dict(os.environ, {'PROCESSING_SERVER': 'true'})
def test_upload_invalid_user_id():
    """Test that invalid user_id is rejected."""
    file_content = b"Test content"
    files = {"file": ("test.txt", io.BytesIO(file_content), "text/plain")}
    
    # Test invalid user_ids
    for invalid_id in [0, 4, 99, -1]:
        data = {"user_id": invalid_id}
        response = client.post("/upload", files=files, data=data)
        assert response.status_code == 400
        assert "Invalid user_id" in response.json()["detail"]


@pytest.mark.unit
@patch.dict(os.environ, {'PROCESSING_SERVER': 'true'})
def test_upload_unsupported_format():
    """Test that unsupported file formats are rejected."""
    file_content = b"Test content"
    files = {"file": ("test.xyz", io.BytesIO(file_content), "application/octet-stream")}
    data = {"user_id": 1}
    
    response = client.post("/upload", files=files, data=data)
    assert response.status_code == 400
    assert "Unsupported file format" in response.json()["detail"]


@pytest.mark.unit
@patch.dict(os.environ, {'PROCESSING_SERVER': 'true'})
@patch('api.upload.DocumentProcessor')
@patch('api.upload.EmbeddingGenerator')
@patch('api.upload.ChunkStore')
@patch('api.upload.DatabaseConnection')
def test_upload_success(mock_db, mock_chunk_store, mock_embedding_gen, mock_doc_processor):
    """Test successful document upload with mocked services."""
    # Setup mocks
    doc_id = uuid4()
    chunk_id = uuid4()
    
    # Mock document processor
    mock_processor_instance = Mock()
    mock_doc_processor.return_value = mock_processor_instance
    
    mock_chunk = Chunk(
        id=chunk_id,
        document_id=doc_id,
        user_id=1,
        chunk_index=0,
        text_content="Test content",
        languages=['en'],
        char_start=0,
        char_end=12,
        created_at=datetime.now()
    )
    
    mock_metadata = DocumentMetadata(
        id=doc_id,
        user_id=1,
        filename="test.txt",
        file_type="text",
        upload_timestamp=datetime.now(),
        detected_languages=['en'],
        file_size=100
    )
    
    mock_result = ProcessingResult(
        document_id=doc_id,
        user_id=1,
        chunks=[mock_chunk],
        detected_languages=['en'],
        processing_time=0.5,
        errors=[],
        metadata=mock_metadata
    )
    
    mock_processor_instance.process_file.return_value = mock_result
    
    # Mock embedding generator
    mock_embedding_instance = Mock()
    mock_embedding_gen.return_value = mock_embedding_instance
    
    mock_embedding_result = Mock()
    mock_embedding_result.embedding = [0.1] * 768  # Mock embedding vector
    mock_embedding_instance.generate_embedding.return_value = mock_embedding_result
    mock_embedding_instance.close = Mock()
    
    # Mock chunk store
    mock_store_instance = Mock()
    mock_chunk_store.return_value = mock_store_instance
    mock_store_instance.store_document.return_value = doc_id
    mock_store_instance.store_chunks.return_value = None
    
    # Mock database connection
    mock_db_instance = Mock()
    mock_db.return_value = mock_db_instance
    mock_db_instance.close = Mock()
    
    # Make request
    file_content = b"Test content"
    files = {"file": ("test.txt", io.BytesIO(file_content), "text/plain")}
    data = {"user_id": 1}
    
    response = client.post("/upload", files=files, data=data)
    
    # Verify response
    assert response.status_code == 200
    response_data = response.json()
    assert response_data["status"] == "success"
    assert response_data["user_id"] == 1
    assert response_data["filename"] == "test.txt"
    assert response_data["chunks_created"] == 1
    assert "en" in response_data["detected_languages"]
    assert response_data["document_id"] == str(doc_id)


@pytest.mark.unit
def test_upload_requires_user_id():
    """Test that user_id is required."""
    file_content = b"Test content"
    files = {"file": ("test.txt", io.BytesIO(file_content), "text/plain")}
    
    # No user_id provided
    response = client.post("/upload", files=files)
    assert response.status_code == 422  # Validation error


@pytest.mark.unit
def test_upload_requires_file():
    """Test that file is required."""
    data = {"user_id": 1}
    
    # No file provided
    response = client.post("/upload", data=data)
    assert response.status_code == 422  # Validation error


@pytest.mark.unit
def test_upload_supported_formats():
    """Test that all supported formats are accepted (endpoint level)."""
    supported_extensions = ['pdf', 'txt', 'jpg', 'jpeg', 'png']
    
    for ext in supported_extensions:
        file_content = b"Test content"
        files = {"file": (f"test.{ext}", io.BytesIO(file_content), "application/octet-stream")}
        data = {"user_id": 1}
        
        response = client.post("/upload", files=files, data=data)
        # Should not be 400 with "Unsupported file format" error
        if response.status_code == 400:
            assert "Unsupported file format" not in response.json()["detail"]
