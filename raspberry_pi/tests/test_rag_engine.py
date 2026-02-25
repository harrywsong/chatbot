"""Unit tests for RAGEngine."""
import pytest
import numpy as np
from uuid import uuid4
from datetime import datetime
from unittest.mock import Mock, MagicMock, patch

from services.rag_engine import RAGEngine, OllamaClient, OllamaError
from models.document import Chunk, ChunkResult, DocumentMetadata, RetrievalResult
from models.user import InvalidUserError


@pytest.fixture
def mock_chunk_store():
    """Create a mock ChunkStore."""
    return Mock()


@pytest.fixture
def mock_ollama_client():
    """Create a mock OllamaClient."""
    client = Mock(spec=OllamaClient)
    # Default: return a random embedding
    client.embed.return_value = np.random.rand(768).astype(np.float32)
    client.health_check.return_value = True
    return client


@pytest.fixture
def rag_engine(mock_chunk_store, mock_ollama_client):
    """Create a RAGEngine instance with mocks."""
    return RAGEngine(
        chunk_store=mock_chunk_store,
        ollama_client=mock_ollama_client,
        embedding_model="nomic-embed-text"
    )


def create_test_chunk(user_id: int, text: str = "Test content") -> Chunk:
    """Helper to create a test chunk."""
    return Chunk(
        id=uuid4(),
        document_id=uuid4(),
        user_id=user_id,
        chunk_index=0,
        text_content=text,
        languages=['en'],
        created_at=datetime.now(),
        metadata={}
    )


def create_test_chunk_result(user_id: int, score: float = 0.9) -> ChunkResult:
    """Helper to create a test chunk result."""
    chunk = create_test_chunk(user_id)
    doc_metadata = DocumentMetadata(
        id=chunk.document_id,
        user_id=user_id,
        filename="test.txt",
        file_type="text",
        upload_timestamp=datetime.now(),
        detected_languages=['en']
    )
    return ChunkResult(
        chunk=chunk,
        similarity_score=score,
        document_metadata=doc_metadata
    )


class TestRAGEngineInitialization:
    """Tests for RAGEngine initialization."""
    
    def test_initialization_with_custom_parameters(
        self, mock_chunk_store, mock_ollama_client
    ):
        """Test RAGEngine initialization with custom parameters."""
        engine = RAGEngine(
            chunk_store=mock_chunk_store,
            ollama_client=mock_ollama_client,
            embedding_model="custom-model"
        )
        
        assert engine.chunk_store == mock_chunk_store
        assert engine.ollama_client == mock_ollama_client
        assert engine.embedding_model == "custom-model"
    
    def test_initialization_creates_default_ollama_client(self, mock_chunk_store):
        """Test RAGEngine creates default OllamaClient if not provided."""
        with patch('services.rag_engine.OllamaClient') as mock_client_class:
            engine = RAGEngine(chunk_store=mock_chunk_store)
            
            mock_client_class.assert_called_once()
            assert engine.ollama_client is not None


class TestRetrieveContext:
    """Tests for retrieve_context method."""
    
    def test_retrieve_context_success(self, rag_engine, mock_chunk_store, mock_ollama_client):
        """Test successful context retrieval."""
        # Setup
        user_id = 1
        query = "What is the weather today?"
        query_embedding = np.random.rand(768).astype(np.float32)
        mock_ollama_client.embed.return_value = query_embedding
        
        chunk_results = [
            create_test_chunk_result(user_id, 0.95),
            create_test_chunk_result(user_id, 0.85),
            create_test_chunk_result(user_id, 0.75)
        ]
        mock_chunk_store.similarity_search.return_value = chunk_results
        
        # Execute
        result = rag_engine.retrieve_context(query, user_id, top_k=3)
        
        # Verify
        assert result.user_id == user_id
        assert len(result.chunks) == 3
        assert result.retrieval_time >= 0  # May be 0 in fast tests
        np.testing.assert_array_equal(result.query_embedding, query_embedding)
        
        # Verify Ollama was called correctly
        mock_ollama_client.embed.assert_called_once_with(query, "nomic-embed-text")
        
        # Verify ChunkStore was called with user_id filter
        mock_chunk_store.similarity_search.assert_called_once()
        call_kwargs = mock_chunk_store.similarity_search.call_args[1]
        assert call_kwargs['user_id'] == user_id
        assert call_kwargs['top_k'] == 3
    
    def test_retrieve_context_with_language_filter(
        self, rag_engine, mock_chunk_store, mock_ollama_client
    ):
        """Test context retrieval with language filter."""
        # Setup
        user_id = 2
        query = "안녕하세요"  # Korean query
        language_filter = ['ko', 'en']
        
        mock_chunk_store.similarity_search.return_value = [
            create_test_chunk_result(user_id, 0.9)
        ]
        
        # Execute
        result = rag_engine.retrieve_context(
            query, user_id, top_k=5, language_filter=language_filter
        )
        
        # Verify
        assert result.user_id == user_id
        
        # Verify language filter was passed to ChunkStore
        call_kwargs = mock_chunk_store.similarity_search.call_args[1]
        assert call_kwargs['language_filter'] == language_filter
    
    def test_retrieve_context_invalid_user_id(self, rag_engine):
        """Test retrieve_context rejects invalid user_id."""
        with pytest.raises(InvalidUserError):
            rag_engine.retrieve_context("test query", user_id=99, top_k=5)
    
    def test_retrieve_context_validates_all_user_ids(self, rag_engine, mock_chunk_store):
        """Test retrieve_context accepts valid user IDs (1, 2, 3)."""
        mock_chunk_store.similarity_search.return_value = []
        
        # Should not raise for valid user IDs
        for user_id in [1, 2, 3]:
            result = rag_engine.retrieve_context("test", user_id, top_k=5)
            assert result.user_id == user_id
    
    def test_retrieve_context_rejects_invalid_user_ids(self, rag_engine):
        """Test retrieve_context rejects invalid user IDs."""
        invalid_ids = [0, 4, -1, 100]
        
        for user_id in invalid_ids:
            with pytest.raises(InvalidUserError):
                rag_engine.retrieve_context("test", user_id, top_k=5)
    
    def test_retrieve_context_ollama_error(self, rag_engine, mock_ollama_client):
        """Test retrieve_context handles Ollama errors."""
        # Setup
        mock_ollama_client.embed.side_effect = OllamaError("Connection failed")
        
        # Execute & Verify
        with pytest.raises(OllamaError) as exc_info:
            rag_engine.retrieve_context("test query", user_id=1, top_k=5)
        
        assert "Connection failed" in str(exc_info.value)
    
    def test_retrieve_context_no_results(
        self, rag_engine, mock_chunk_store, mock_ollama_client
    ):
        """Test retrieve_context when no chunks are found."""
        # Setup
        mock_chunk_store.similarity_search.return_value = []
        
        # Execute
        result = rag_engine.retrieve_context("test query", user_id=1, top_k=5)
        
        # Verify
        assert len(result.chunks) == 0
        assert result.user_id == 1
    
    def test_retrieve_context_cross_lingual(
        self, rag_engine, mock_chunk_store, mock_ollama_client
    ):
        """Test cross-lingual retrieval (Korean query → English chunks)."""
        # Setup
        user_id = 1
        korean_query = "오늘 날씨가 어때요?"
        
        # Create English chunks
        english_chunk = create_test_chunk(user_id, "The weather is nice today")
        english_chunk.languages = ['en']
        chunk_result = ChunkResult(
            chunk=english_chunk,
            similarity_score=0.85,
            document_metadata=None
        )
        mock_chunk_store.similarity_search.return_value = [chunk_result]
        
        # Execute
        result = rag_engine.retrieve_context(korean_query, user_id, top_k=5)
        
        # Verify - should retrieve English chunks for Korean query
        assert len(result.chunks) > 0
        assert result.chunks[0].chunk.languages == ['en']
    
    def test_retrieve_context_ranking_by_score(
        self, rag_engine, mock_chunk_store, mock_ollama_client
    ):
        """Test that retrieved chunks are ranked by relevance score."""
        # Setup
        user_id = 1
        chunk_results = [
            create_test_chunk_result(user_id, 0.95),
            create_test_chunk_result(user_id, 0.85),
            create_test_chunk_result(user_id, 0.75),
            create_test_chunk_result(user_id, 0.65)
        ]
        mock_chunk_store.similarity_search.return_value = chunk_results
        
        # Execute
        result = rag_engine.retrieve_context("test query", user_id, top_k=4)
        
        # Verify - scores should be in descending order
        scores = [cr.similarity_score for cr in result.chunks]
        assert scores == sorted(scores, reverse=True)
        assert scores[0] == 0.95
        assert scores[-1] == 0.65


class TestUserIsolation:
    """Tests for user isolation in RAGEngine."""
    
    def test_user_isolation_enforced(
        self, rag_engine, mock_chunk_store, mock_ollama_client
    ):
        """Test that user 1 only gets user 1's chunks."""
        # Setup
        user_id = 1
        
        # Only user 1's chunks should be returned
        chunk_results = [
            create_test_chunk_result(user_id=1, score=0.9),
            create_test_chunk_result(user_id=1, score=0.8)
        ]
        mock_chunk_store.similarity_search.return_value = chunk_results
        
        # Execute
        result = rag_engine.retrieve_context("test", user_id=1, top_k=5)
        
        # Verify - all chunks belong to user 1
        assert all(cr.chunk.user_id == 1 for cr in result.chunks)
        
        # Verify ChunkStore was called with user_id=1
        call_kwargs = mock_chunk_store.similarity_search.call_args[1]
        assert call_kwargs['user_id'] == 1
    
    def test_user_isolation_across_all_users(
        self, rag_engine, mock_chunk_store, mock_ollama_client
    ):
        """Test user isolation for all three users."""
        for user_id in [1, 2, 3]:
            # Setup - each user gets their own chunks
            chunk_results = [create_test_chunk_result(user_id, 0.9)]
            mock_chunk_store.similarity_search.return_value = chunk_results
            
            # Execute
            result = rag_engine.retrieve_context("test", user_id, top_k=5)
            
            # Verify
            assert result.user_id == user_id
            assert all(cr.chunk.user_id == user_id for cr in result.chunks)


class TestServiceHealth:
    """Tests for service health check."""
    
    def test_check_service_health_healthy(self, rag_engine, mock_ollama_client):
        """Test health check when service is healthy."""
        mock_ollama_client.health_check.return_value = True
        
        assert rag_engine.check_service_health() is True
    
    def test_check_service_health_unhealthy(self, rag_engine, mock_ollama_client):
        """Test health check when service is unhealthy."""
        mock_ollama_client.health_check.return_value = False
        
        assert rag_engine.check_service_health() is False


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
    def test_embed_success(self, mock_httpx_client_class):
        """Test successful embedding generation."""
        # Setup
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "embedding": [0.1, 0.2, 0.3, 0.4]
        }
        
        mock_client_instance = Mock()
        mock_client_instance.post.return_value = mock_response
        mock_httpx_client_class.return_value = mock_client_instance
        
        # Test
        client = OllamaClient()
        embedding = client.embed("test text", "nomic-embed-text")
        
        # Verify
        assert isinstance(embedding, np.ndarray)
        assert len(embedding) == 4
        np.testing.assert_array_almost_equal(embedding, [0.1, 0.2, 0.3, 0.4])
    
    @patch('httpx.Client')
    def test_embed_error_response(self, mock_httpx_client_class):
        """Test embedding generation with error response."""
        # Setup
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.text = "Internal server error"
        
        mock_client_instance = Mock()
        mock_client_instance.post.return_value = mock_response
        mock_httpx_client_class.return_value = mock_client_instance
        
        # Test
        client = OllamaClient()
        
        with pytest.raises(OllamaError) as exc_info:
            client.embed("test text", "nomic-embed-text")
        
        assert "500" in str(exc_info.value)
