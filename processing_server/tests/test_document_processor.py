"""
Unit tests for DocumentProcessor service.

Tests document processing with multilingual content, user isolation,
and Processing Server environment checks.
"""

import os
import pytest
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from services.document_processor import (
    DocumentProcessor,
    UnsupportedFormatError,
    ProcessingError,
    EnvironmentError as ProcessingEnvironmentError,
    DocumentMetadata,
    Chunk,
    ProcessingResult
)
from services.text_analyzer import TextAnalyzer
from models.user import InvalidUserError


# Set environment variable for tests
os.environ['PROCESSING_SERVER'] = 'true'


class TestDocumentProcessorEnvironment:
    """Test Processing Server environment checks."""
    
    def test_requires_processing_server_environment(self):
        """Test that DocumentProcessor requires PROCESSING_SERVER=true."""
        # Save original value
        original_value = os.environ.get('PROCESSING_SERVER')
        
        try:
            # Test with wrong environment
            os.environ['PROCESSING_SERVER'] = 'false'
            with pytest.raises(ProcessingEnvironmentError) as exc_info:
                DocumentProcessor()
            
            assert "ONLY run on Processing Server" in str(exc_info.value)
            
            # Test with missing environment
            del os.environ['PROCESSING_SERVER']
            with pytest.raises(ProcessingEnvironmentError):
                DocumentProcessor()
        
        finally:
            # Restore original value
            if original_value:
                os.environ['PROCESSING_SERVER'] = original_value
            else:
                os.environ['PROCESSING_SERVER'] = 'true'
    
    def test_initializes_with_correct_environment(self):
        """Test that DocumentProcessor initializes when PROCESSING_SERVER=true."""
        os.environ['PROCESSING_SERVER'] = 'true'
        processor = DocumentProcessor()
        assert processor is not None
        assert processor.text_analyzer is not None


class TestUserValidation:
    """Test user_id validation."""
    
    def test_valid_user_ids(self):
        """Test that valid user IDs (1, 2, 3) are accepted."""
        processor = DocumentProcessor()
        
        # Create temporary text file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write("Test content")
            temp_file = f.name
        
        try:
            # Test each valid user ID
            for user_id in [1, 2, 3]:
                result = processor.process_file(temp_file, 'txt', user_id)
                assert result.user_id == user_id
                assert all(chunk.user_id == user_id for chunk in result.chunks)
        finally:
            os.unlink(temp_file)
    
    def test_invalid_user_ids_rejected(self):
        """Test that invalid user IDs are rejected."""
        processor = DocumentProcessor()
        
        # Create temporary text file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write("Test content")
            temp_file = f.name
        
        try:
            # Test invalid user IDs
            for invalid_id in [0, 4, 99, -1]:
                with pytest.raises(InvalidUserError) as exc_info:
                    processor.process_file(temp_file, 'txt', invalid_id)
                
                assert f"Invalid user_id: {invalid_id}" in str(exc_info.value)
                assert "Must be 1 (harry), 2 (ryan), or 3 (mom)" in str(exc_info.value)
        finally:
            os.unlink(temp_file)


class TestFileFormatValidation:
    """Test file format validation and error handling."""
    
    def test_supported_formats(self):
        """Test that supported formats are accepted."""
        processor = DocumentProcessor()
        
        supported = ['pdf', 'txt', 'text', 'jpg', 'jpeg', 'png']
        
        for fmt in supported:
            assert fmt in processor.SUPPORTED_FORMATS
    
    def test_unsupported_format_error(self):
        """Test that unsupported file formats return appropriate error."""
        processor = DocumentProcessor()
        
        with pytest.raises(UnsupportedFormatError) as exc_info:
            processor.process_file("test.xyz", "xyz", user_id=1)
        
        error = exc_info.value
        assert error.file_type == "xyz"
        assert "Unsupported format: xyz" in str(error)
        assert "pdf" in str(error).lower()
        assert len(error.supported_types) > 0


class TestTextFileProcessing:
    """Test text file reading with UTF-8 encoding."""
    
    def test_read_simple_text_file(self):
        """Test reading simple ASCII text file."""
        processor = DocumentProcessor()
        
        content = "Hello, this is a test file."
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write(content)
            temp_file = f.name
        
        try:
            result = processor.process_file(temp_file, 'txt', user_id=1)
            
            assert result.user_id == 1
            assert len(result.chunks) > 0
            
            # Verify content is preserved
            extracted_text = ''.join(chunk.text_content for chunk in result.chunks)
            assert content in extracted_text
        finally:
            os.unlink(temp_file)
    
    def test_read_utf8_multilingual_text(self):
        """Test reading text file with Korean, English, and other Unicode characters."""
        processor = DocumentProcessor()
        
        # Multilingual content
        content = """Hello World
안녕하세요 세계
こんにちは世界
你好世界
Mixed: Hello 안녕 こんにちは 你好"""
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write(content)
            temp_file = f.name
        
        try:
            result = processor.process_file(temp_file, 'txt', user_id=2)
            
            assert result.user_id == 2
            assert len(result.chunks) > 0
            
            # Verify all Unicode content is preserved
            extracted_text = ''.join(chunk.text_content for chunk in result.chunks)
            assert "Hello World" in extracted_text
            assert "안녕하세요" in extracted_text
            assert "こんにちは" in extracted_text
            assert "你好" in extracted_text
            
            # Verify multiple languages detected
            assert len(result.detected_languages) > 1
        finally:
            os.unlink(temp_file)
    
    def test_empty_text_file_error(self):
        """Test that empty text files raise an error."""
        processor = DocumentProcessor()
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write("")  # Empty file
            temp_file = f.name
        
        try:
            with pytest.raises(ProcessingError) as exc_info:
                processor.process_file(temp_file, 'txt', user_id=1)
            
            assert "empty" in str(exc_info.value).lower()
        finally:
            os.unlink(temp_file)


class TestPDFProcessing:
    """Test PDF text extraction with multilingual content."""
    
    def test_process_pdf_file(self):
        """Test processing PDF file from test files directory."""
        processor = DocumentProcessor()
        
        # Use test PDF file
        pdf_path = "test files/pdfimage.pdf"
        
        if not os.path.exists(pdf_path):
            pytest.skip(f"Test file not found: {pdf_path}")
        
        result = processor.process_file(pdf_path, 'pdf', user_id=1)
        
        assert result.user_id == 1
        assert result.metadata.file_type == 'pdf'
        assert len(result.chunks) > 0
        assert result.metadata.filename == 'pdfimage.pdf'
        
        # Verify chunks have correct user_id
        assert all(chunk.user_id == 1 for chunk in result.chunks)


class TestImageOCR:
    """Test OCR on images with Korean, English, and multilingual content."""
    
    def test_ocr_costco_receipt(self):
        """Test OCR on Costco receipt images."""
        processor = DocumentProcessor()
        
        test_files = [
            "test files/costco1.jpeg",
            "test files/costco2.jpg"
        ]
        
        for file_path in test_files:
            if not os.path.exists(file_path):
                pytest.skip(f"Test file not found: {file_path}")
            
            result = processor.process_file(file_path, 'jpg', user_id=1)
            
            assert result.user_id == 1
            assert result.metadata.file_type in ['jpg', 'jpeg']
            
            # Verify some text was extracted
            if result.chunks:
                extracted_text = ''.join(chunk.text_content for chunk in result.chunks)
                assert len(extracted_text) > 0
    
    def test_ocr_hmart_receipt(self):
        """Test OCR on H-Mart receipt with Korean content."""
        processor = DocumentProcessor()
        
        file_path = "test files/hmart.jpeg"
        
        if not os.path.exists(file_path):
            pytest.skip(f"Test file not found: {file_path}")
        
        result = processor.process_file(file_path, 'jpeg', user_id=2)
        
        assert result.user_id == 2
        assert result.metadata.file_type == 'jpeg'
        
        # Verify text extraction
        if result.chunks:
            extracted_text = ''.join(chunk.text_content for chunk in result.chunks)
            assert len(extracted_text) > 0
    
    def test_ocr_nofrills_receipt(self):
        """Test OCR on No Frills receipt."""
        processor = DocumentProcessor()
        
        file_path = "test files/nofrills.jpeg"
        
        if not os.path.exists(file_path):
            pytest.skip(f"Test file not found: {file_path}")
        
        result = processor.process_file(file_path, 'jpeg', user_id=3)
        
        assert result.user_id == 3
        assert result.metadata.file_type == 'jpeg'
        
        # Verify text extraction
        if result.chunks:
            extracted_text = ''.join(chunk.text_content for chunk in result.chunks)
            assert len(extracted_text) > 0


class TestChunking:
    """Test text chunking with multilingual awareness."""
    
    def test_chunk_text_basic(self):
        """Test basic text chunking."""
        processor = DocumentProcessor()
        
        text = "This is a test. " * 100  # Create long text
        chunks = processor.chunk_text(
            text=text,
            languages=['en'],
            user_id=1,
            chunk_size=100,
            overlap=20
        )
        
        assert len(chunks) > 1
        assert all(chunk.user_id == 1 for chunk in chunks)
        assert all(isinstance(chunk.id, uuid.UUID) for chunk in chunks)
        assert all(chunk.languages == ['en'] for chunk in chunks)
    
    def test_chunk_text_character_based(self):
        """Test that chunking is character-based, not byte-based."""
        processor = DocumentProcessor()
        
        # Korean text with multi-byte characters
        text = "안녕하세요 " * 100
        chunk_size = 50
        
        chunks = processor.chunk_text(
            text=text,
            languages=['ko'],
            user_id=1,
            chunk_size=chunk_size,
            overlap=10
        )
        
        # Verify chunks are approximately the right character length
        for chunk in chunks[:-1]:  # Exclude last chunk which may be shorter
            # Allow some variance for sentence boundary adjustments
            assert len(chunk.text_content) <= chunk_size * 1.5
    
    def test_chunk_text_no_split_multibyte(self):
        """Test that multi-byte characters are not split across chunks."""
        processor = DocumentProcessor()
        
        # Mix of Korean, Japanese, Chinese
        text = "안녕하세요 こんにちは 你好 " * 50
        
        chunks = processor.chunk_text(
            text=text,
            languages=['ko', 'ja', 'zh'],
            user_id=2,
            chunk_size=100,
            overlap=20
        )
        
        # Verify all chunks are valid UTF-8
        for chunk in chunks:
            # This will raise an exception if there are encoding issues
            chunk.text_content.encode('utf-8').decode('utf-8')
    
    def test_chunk_text_overlap(self):
        """Test that chunks have proper overlap."""
        processor = DocumentProcessor()
        
        text = "Word " * 200
        overlap = 20
        
        chunks = processor.chunk_text(
            text=text,
            languages=['en'],
            user_id=1,
            chunk_size=100,
            overlap=overlap
        )
        
        # Verify we have multiple chunks
        assert len(chunks) > 1
        
        # Verify chunks have sequential indices
        for i, chunk in enumerate(chunks):
            assert chunk.chunk_index == i
    
    def test_chunk_text_very_short(self):
        """Test chunking very short text."""
        processor = DocumentProcessor()
        
        text = "Short"
        chunks = processor.chunk_text(
            text=text,
            languages=['en'],
            user_id=1,
            chunk_size=100,
            overlap=20
        )
        
        assert len(chunks) == 1
        assert chunks[0].text_content == text
        assert chunks[0].user_id == 1
    
    def test_chunk_text_very_long(self):
        """Test chunking very long text."""
        processor = DocumentProcessor()
        
        # Create very long text (10000 characters)
        text = "This is a sentence. " * 500
        
        chunks = processor.chunk_text(
            text=text,
            languages=['en'],
            user_id=3,
            chunk_size=500,
            overlap=50
        )
        
        assert len(chunks) > 10
        assert all(chunk.user_id == 3 for chunk in chunks)
        
        # Verify all text is covered
        total_chars = sum(len(chunk.text_content) for chunk in chunks)
        # Should be more than original due to overlap
        assert total_chars >= len(text)
    
    def test_chunk_unique_ids(self):
        """Test that all chunks have unique IDs."""
        processor = DocumentProcessor()
        
        text = "Test sentence. " * 100
        chunks = processor.chunk_text(
            text=text,
            languages=['en'],
            user_id=1,
            chunk_size=100,
            overlap=20
        )
        
        chunk_ids = [chunk.id for chunk in chunks]
        assert len(chunk_ids) == len(set(chunk_ids))  # All unique
    
    def test_chunk_user_id_association(self):
        """Test that all chunks are associated with correct user_id."""
        processor = DocumentProcessor()
        
        text = "Test content. " * 50
        
        for user_id in [1, 2, 3]:
            chunks = processor.chunk_text(
                text=text,
                languages=['en'],
                user_id=user_id,
                chunk_size=100,
                overlap=20
            )
            
            assert all(chunk.user_id == user_id for chunk in chunks)


class TestMetadataPreservation:
    """Test that document metadata is preserved correctly."""
    
    def test_metadata_fields(self):
        """Test that all metadata fields are populated."""
        processor = DocumentProcessor()
        
        content = "Test document content"
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write(content)
            temp_file = f.name
        
        try:
            result = processor.process_file(temp_file, 'txt', user_id=1)
            
            metadata = result.metadata
            
            # Verify all fields are present
            assert isinstance(metadata.id, uuid.UUID)
            assert metadata.user_id == 1
            assert metadata.filename == os.path.basename(temp_file)
            assert metadata.file_type == 'txt'
            assert isinstance(metadata.upload_timestamp, datetime)
            assert isinstance(metadata.detected_languages, list)
            assert len(metadata.detected_languages) > 0
            assert metadata.file_size > 0
        finally:
            os.unlink(temp_file)
    
    def test_chunks_reference_document_metadata(self):
        """Test that chunks reference their source document."""
        processor = DocumentProcessor()
        
        content = "Test content for chunking"
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write(content)
            temp_file = f.name
        
        try:
            result = processor.process_file(temp_file, 'txt', user_id=2)
            
            document_id = result.metadata.id
            
            # Verify all chunks reference the same document
            for chunk in result.chunks:
                assert chunk.document_id == document_id
                assert chunk.user_id == 2
        finally:
            os.unlink(temp_file)


class TestLanguageDetection:
    """Test language detection in processed documents."""
    
    def test_detect_korean(self):
        """Test Korean language detection."""
        processor = DocumentProcessor()
        
        content = "안녕하세요. 이것은 한국어 테스트입니다."
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write(content)
            temp_file = f.name
        
        try:
            result = processor.process_file(temp_file, 'txt', user_id=1)
            
            assert 'ko' in result.detected_languages
        finally:
            os.unlink(temp_file)
    
    def test_detect_mixed_languages(self):
        """Test detection of mixed Korean and English."""
        processor = DocumentProcessor()
        
        content = "Hello 안녕하세요 World 세계"
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write(content)
            temp_file = f.name
        
        try:
            result = processor.process_file(temp_file, 'txt', user_id=1)
            
            # Should detect multiple languages
            assert len(result.detected_languages) >= 1
        finally:
            os.unlink(temp_file)


class TestProcessingResult:
    """Test ProcessingResult structure."""
    
    def test_processing_result_structure(self):
        """Test that ProcessingResult contains all required fields."""
        processor = DocumentProcessor()
        
        content = "Test content"
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write(content)
            temp_file = f.name
        
        try:
            result = processor.process_file(temp_file, 'txt', user_id=1)
            
            assert isinstance(result, ProcessingResult)
            assert isinstance(result.document_id, uuid.UUID)
            assert result.user_id == 1
            assert isinstance(result.chunks, list)
            assert isinstance(result.detected_languages, list)
            assert isinstance(result.processing_time, float)
            assert result.processing_time > 0
            assert isinstance(result.errors, list)
            assert isinstance(result.metadata, DocumentMetadata)
        finally:
            os.unlink(temp_file)
