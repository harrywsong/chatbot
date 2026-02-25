"""
Unit tests for EmbeddingGenerator service.

Tests embedding generation, retry logic, batch processing, user_id tracking,
and Processing Server environment checks.
"""

import os
import pytest
import numpy as np
from unittest.mock import Mock, patch, MagicMock
import httpx

from services.embedding_generator import (
    EmbeddingGenerator,
    OllamaClient,
    EmbeddingError,
    OllamaError,
    EnvironmentError as EmbeddingEnvironmentError,
    EmbeddingResult
)
from models.user import InvalidUserError


class TestOllamaClient:
    """Tests for OllamaClient wrapper."""
    
    def test_ollama_client_initialization(self):
        """Test OllamaClient initializes with correct parameters."""
        client = OllamaClient(base_url="http://test:11434", timeout=60.0)
        
        assert client.base_url == "http://test:11434"
        assert client.timeout == 60.0
        assert client.client is not None
    
    def test_ollama_client_strips_trailing_slash(self):
        """Test OllamaClient strips trailing slash from base_url."""
        client = OllamaClient(base_url="http://test:11434/")
        
        assert client.base_url == "http://test:11434"
    
    @patch('httpx.Client')
    def test_embed_success(self, mock_client_class):
        """Test successful embedding generation."""
        # Setup mock
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "embedding": [0.1, 0.2, 0.3, 0.4]
        }
        
        mock_client_instance = Mock()
        mock_client_instance.post.return_value = mock_response
        mock_client_class.return_value = mock_client_instance
        
        # Test
        client = OllamaClient()
        embedding = client.embed("test text", "nomic-embed-text")
        
        # Verify
        assert isinstance(embedding, np.ndarray)
        assert len(embedding) == 4
        assert embedding.dtype == np.float32
        np.testing.assert_array_almost_equal(embedding, [0.1, 0.2, 0.3, 0.4])
        
        mock_client_instance.post.assert_called_once()
        call_args = mock_client_instance.post.call_args
        assert "api/embeddings" in call_args[0][0]
        assert call_args[1]["json"]["model"] == "nomic-embed-text"
        assert call_args[1]["json"]["prompt"] == "test text"
    
    @patch('httpx.Client')
    def test_embed_api_error(self, mock_client_class):
        """Test embedding generation with API error."""
        # Setup mock
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.text = "Internal server error"
        
        mock_client_instance = Mock()
        mock_client_instance.post.return_value = mock_response
        mock_client_class.return_value = mock_client_instance
        
        # Test
        client = OllamaClient()
        
        with pytest.raises(OllamaError) as exc_info:
            client.embed("test text", "nomic-embed-text")
        
        assert "status 500" in str(exc_info.value)
    
    @patch('httpx.Client')
    def test_embed_timeout(self, mock_client_class):
        """Test embedding generation with timeout."""
        # Setup mock
        mock_client_instance = Mock()
        mock_client_instance.post.side_effect = httpx.TimeoutException("Timeout")
        mock_client_class.return_value = mock_client_instance
        
        # Test
        client = OllamaClient()
        
        with pytest.raises(OllamaError) as exc_info:
            client.embed("test text", "nomic-embed-text")
        
        assert "timeout" in str(exc_info.value).lower()
    
    @patch('httpx.Client')
    def test_embed_missing_embedding_in_response(self, mock_client_class):
        """Test embedding generation with missing embedding in response."""
        # Setup mock
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"error": "No embedding"}
        
        mock_client_instance = Mock()
        mock_client_instance.post.return_value = mock_response
        mock_client_class.return_value = mock_client_instance
        
        # Test
        client = OllamaClient()
        
        with pytest.raises(OllamaError) as exc_info:
            client.embed("test text", "nomic-embed-text")
        
        assert "No embedding in response" in str(exc_info.value)
    
    @patch('httpx.Client')
    def test_health_check_success(self, mock_client_class):
        """Test health check returns True when service is available."""
        # Setup mock
        mock_response = Mock()
        mock_response.status_code = 200
        
        mock_client_instance = Mock()
        mock_client_instance.get.return_value = mock_response
        mock_client_class.return_value = mock_client_instance
        
        # Test
        client = OllamaClient()
        result = client.health_check()
        
        assert result is True
    
    @patch('httpx.Client')
    def test_health_check_failure(self, mock_client_class):
        """Test health check returns False when service is unavailable."""
        # Setup mock
        mock_client_instance = Mock()
        mock_client_instance.get.side_effect = httpx.RequestError("Connection failed")
        mock_client_class.return_value = mock_client_instance
        
        # Test
        client = OllamaClient()
        result = client.health_check()
        
        assert result is False


class TestEmbeddingGenerator:
    """Tests for EmbeddingGenerator service."""
    
    @pytest.fixture
    def mock_ollama_client(self):
        """Create a mock OllamaClient."""
        client = Mock(spec=OllamaClient)
        client.embed.return_value = np.random.rand(768).astype(np.float32)
        client.health_check.return_value = True
        return client
    
    @pytest.fixture
    def set_processing_server_env(self):
        """Set PROCESSING_SERVER environment variable."""
        os.environ['PROCESSING_SERVER'] = 'true'
        yield
        # Cleanup
        if 'PROCESSING_SERVER' in os.environ:
            del os.environ['PROCESSING_SERVER']
    
    def test_environment_check_fails_without_env_var(self):
        """Test EmbeddingGenerator raises error when not on Processing Server."""
        # Ensure env var is not set
        if 'PROCESSING_SERVER' in os.environ:
            del os.environ['PROCESSING_SERVER']
        
        with pytest.raises(EmbeddingEnvironmentError) as exc_info:
            EmbeddingGenerator()
        
        assert "ONLY run on Processing Server" in str(exc_info.value)
    
    def test_environment_check_passes_with_env_var(self, set_processing_server_env, mock_ollama_client):
        """Test EmbeddingGenerator initializes when PROCESSING_SERVER is set."""
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client)
        
        assert generator is not None
        assert generator.ollama_client == mock_ollama_client
    
    def test_initialization_with_custom_parameters(self, set_processing_server_env, mock_ollama_client):
        """Test EmbeddingGenerator initialization with custom parameters."""
        generator = EmbeddingGenerator(
            ollama_client=mock_ollama_client,
            model_name="custom-model",
            max_retries=5
        )
        
        assert generator.model_name == "custom-model"
        assert generator.max_retries == 5
        assert generator.ollama_client == mock_ollama_client
    
    def test_generate_embedding_success(self, set_processing_server_env, mock_ollama_client):
        """Test successful embedding generation."""
        # Setup
        expected_embedding = np.random.rand(768).astype(np.float32)
        mock_ollama_client.embed.return_value = expected_embedding
        
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client)
        
        # Test
        result = generator.generate_embedding(
            text="Test text content",
            chunk_id="chunk-123",
            languages=["en"],
            user_id=1
        )
        
        # Verify
        assert isinstance(result, EmbeddingResult)
        assert result.chunk_id == "chunk-123"
        assert result.user_id == 1
        assert result.languages == ["en"]
        assert result.model_name == "nomic-embed-text"
        assert result.generation_time >= 0  # Allow for very fast execution
        np.testing.assert_array_equal(result.embedding, expected_embedding)
        
        mock_ollama_client.embed.assert_called_once_with("Test text content", "nomic-embed-text")
    
    def test_generate_embedding_with_multilingual_content(self, set_processing_server_env, mock_ollama_client):
        """Test embedding generation with multilingual content."""
        # Setup
        expected_embedding = np.random.rand(768).astype(np.float32)
        mock_ollama_client.embed.return_value = expected_embedding
        
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client)
        
        # Test with Korean and English
        result = generator.generate_embedding(
            text="Hello 안녕하세요",
            chunk_id="chunk-456",
            languages=["en", "ko"],
            user_id=2
        )
        
        # Verify
        assert result.languages == ["en", "ko"]
        assert result.user_id == 2
    
    def test_generate_embedding_invalid_user_id(self, set_processing_server_env, mock_ollama_client):
        """Test embedding generation rejects invalid user_id."""
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client)
        
        with pytest.raises(InvalidUserError) as exc_info:
            generator.generate_embedding(
                text="Test text",
                chunk_id="chunk-789",
                languages=["en"],
                user_id=99
            )
        
        assert "Invalid user_id: 99" in str(exc_info.value)
    
    def test_generate_embedding_retry_logic(self, set_processing_server_env, mock_ollama_client):
        """Test retry logic on Ollama failures."""
        # Setup: fail twice, then succeed
        expected_embedding = np.random.rand(768).astype(np.float32)
        mock_ollama_client.embed.side_effect = [
            OllamaError("Connection failed"),
            OllamaError("Connection failed"),
            expected_embedding
        ]
        
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client, max_retries=3)
        
        # Test
        result = generator.generate_embedding(
            text="Test text",
            chunk_id="chunk-retry",
            languages=["en"],
            user_id=1
        )
        
        # Verify
        assert mock_ollama_client.embed.call_count == 3
        np.testing.assert_array_equal(result.embedding, expected_embedding)
    
    def test_generate_embedding_fails_after_max_retries(self, set_processing_server_env, mock_ollama_client):
        """Test embedding generation fails after max retries."""
        # Setup: always fail
        mock_ollama_client.embed.side_effect = OllamaError("Connection failed")
        
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client, max_retries=3)
        
        # Test
        with pytest.raises(EmbeddingError) as exc_info:
            generator.generate_embedding(
                text="Test text",
                chunk_id="chunk-fail",
                languages=["en"],
                user_id=1
            )
        
        # Verify
        assert "Failed to generate embedding after 3 attempts" in str(exc_info.value)
        assert mock_ollama_client.embed.call_count == 3
    
    def test_generate_embedding_user_id_association(self, set_processing_server_env, mock_ollama_client):
        """Test user_id is correctly associated with embeddings."""
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client)
        
        # Test for each valid user
        for user_id in [1, 2, 3]:
            result = generator.generate_embedding(
                text=f"Text for user {user_id}",
                chunk_id=f"chunk-user-{user_id}",
                languages=["en"],
                user_id=user_id
            )
            
            assert result.user_id == user_id
    
    def test_generate_batch_success(self, set_processing_server_env, mock_ollama_client):
        """Test batch embedding generation."""
        # Setup
        mock_ollama_client.embed.return_value = np.random.rand(768).astype(np.float32)
        
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client)
        
        # Test
        texts = ["Text 1", "Text 2", "Text 3"]
        chunk_ids = ["chunk-1", "chunk-2", "chunk-3"]
        languages_list = [["en"], ["ko"], ["en", "ko"]]
        user_ids = [1, 2, 3]
        
        results = generator.generate_batch(texts, chunk_ids, languages_list, user_ids)
        
        # Verify
        assert len(results) == 3
        assert mock_ollama_client.embed.call_count == 3
        
        for i, result in enumerate(results):
            assert result.chunk_id == chunk_ids[i]
            assert result.user_id == user_ids[i]
            assert result.languages == languages_list[i]
    
    def test_generate_batch_mismatched_lengths(self, set_processing_server_env, mock_ollama_client):
        """Test batch generation rejects mismatched input lengths."""
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client)
        
        with pytest.raises(ValueError) as exc_info:
            generator.generate_batch(
                texts=["Text 1", "Text 2"],
                chunk_ids=["chunk-1"],  # Wrong length
                languages_list=[["en"], ["ko"]],
                user_ids=[1, 2]
            )
        
        assert "same length" in str(exc_info.value)
    
    def test_generate_batch_invalid_user_id(self, set_processing_server_env, mock_ollama_client):
        """Test batch generation rejects invalid user_id."""
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client)
        
        with pytest.raises(InvalidUserError):
            generator.generate_batch(
                texts=["Text 1"],
                chunk_ids=["chunk-1"],
                languages_list=[["en"]],
                user_ids=[99]  # Invalid user_id
            )
    
    def test_generate_batch_partial_failure(self, set_processing_server_env, mock_ollama_client):
        """Test batch generation continues on partial failures."""
        # Setup: fail on second item
        mock_ollama_client.embed.side_effect = [
            np.random.rand(768).astype(np.float32),  # Success
            OllamaError("Failed"),  # Fail all retries
            OllamaError("Failed"),
            OllamaError("Failed"),
            np.random.rand(768).astype(np.float32)   # Success
        ]
        
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client, max_retries=3)
        
        # Test
        results = generator.generate_batch(
            texts=["Text 1", "Text 2", "Text 3"],
            chunk_ids=["chunk-1", "chunk-2", "chunk-3"],
            languages_list=[["en"], ["ko"], ["ja"]],
            user_ids=[1, 2, 3]
        )
        
        # Verify: should have 2 successful results (1st and 3rd)
        assert len(results) == 2
        assert results[0].chunk_id == "chunk-1"
        assert results[1].chunk_id == "chunk-3"
    
    def test_check_service_health(self, set_processing_server_env, mock_ollama_client):
        """Test service health check."""
        mock_ollama_client.health_check.return_value = True
        
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client)
        
        assert generator.check_service_health() is True
        mock_ollama_client.health_check.assert_called_once()
    
    def test_check_service_health_failure(self, set_processing_server_env, mock_ollama_client):
        """Test service health check when service is down."""
        mock_ollama_client.health_check.return_value = False
        
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client)
        
        assert generator.check_service_health() is False
    
    def test_close_client(self, set_processing_server_env, mock_ollama_client):
        """Test closing the Ollama client."""
        generator = EmbeddingGenerator(ollama_client=mock_ollama_client)
        
        generator.close()
        
        mock_ollama_client.close.assert_called_once()


class TestEmbeddingGeneratorIntegration:
    """Integration tests for EmbeddingGenerator with real-like scenarios."""
    
    @pytest.fixture
    def set_processing_server_env(self):
        """Set PROCESSING_SERVER environment variable."""
        os.environ['PROCESSING_SERVER'] = 'true'
        yield
        if 'PROCESSING_SERVER' in os.environ:
            del os.environ['PROCESSING_SERVER']
    
    def test_multilingual_embedding_workflow(self, set_processing_server_env):
        """Test complete workflow with multilingual content."""
        # Setup mock client
        mock_client = Mock(spec=OllamaClient)
        mock_client.embed.return_value = np.random.rand(768).astype(np.float32)
        
        generator = EmbeddingGenerator(ollama_client=mock_client)
        
        # Test with Korean, English, and mixed content
        test_cases = [
            ("Hello world", ["en"], 1),
            ("안녕하세요", ["ko"], 2),
            ("Hello 안녕하세요 world", ["en", "ko"], 3),
            ("漢字 Hanja test", ["zh", "en"], 1)
        ]
        
        for text, languages, user_id in test_cases:
            result = generator.generate_embedding(
                text=text,
                chunk_id=f"chunk-{user_id}",
                languages=languages,
                user_id=user_id
            )
            
            assert result.languages == languages
            assert result.user_id == user_id
            assert isinstance(result.embedding, np.ndarray)
    
    def test_exponential_backoff_timing(self, set_processing_server_env):
        """Test that retry logic uses exponential backoff."""
        import time
        
        mock_client = Mock(spec=OllamaClient)
        
        # Track call times
        call_times = []
        
        def mock_embed(*args, **kwargs):
            call_times.append(time.time())
            if len(call_times) < 3:
                raise OllamaError("Temporary failure")
            return np.random.rand(768).astype(np.float32)
        
        mock_client.embed.side_effect = mock_embed
        
        generator = EmbeddingGenerator(ollama_client=mock_client, max_retries=3)
        
        # Test
        result = generator.generate_embedding(
            text="Test",
            chunk_id="chunk-backoff",
            languages=["en"],
            user_id=1
        )
        
        # Verify exponential backoff (approximately 1s, 2s between retries)
        assert len(call_times) == 3
        
        # First retry should wait ~1 second
        if len(call_times) >= 2:
            delay1 = call_times[1] - call_times[0]
            assert 0.9 < delay1 < 1.5  # Allow some tolerance
        
        # Second retry should wait ~2 seconds
        if len(call_times) >= 3:
            delay2 = call_times[2] - call_times[1]
            assert 1.9 < delay2 < 2.5  # Allow some tolerance
