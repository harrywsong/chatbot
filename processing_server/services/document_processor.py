"""
Document Processor Service for Processing Server ONLY

This module handles document parsing, text extraction, and chunking with
multilingual support and user isolation. It runs ONLY on the Processing Server
with RTX 4080 GPU, never on the Raspberry Pi.

Supported formats: PDF, plain text, and common image formats.
Image files and image-based PDFs are processed via the VisionProcessor.
"""

import os
import uuid
from datetime import datetime
from typing import List, Optional
from dataclasses import dataclass
import logging

# PDF processing
import PyPDF2
import pdfplumber

# Text analysis
from services.text_analyzer import TextAnalyzer, LanguageInfo
from services.vision_processor import VisionProcessor, VisionError
from models.user import validate_user_id, InvalidUserError

logger = logging.getLogger(__name__)


class UnsupportedFormatError(Exception):
    """Raised when file format is not supported."""

    def __init__(self, file_type: str, supported_types: List[str]):
        self.file_type = file_type
        self.supported_types = supported_types
        super().__init__(
            f"Unsupported format: {file_type}. Supported formats: {', '.join(supported_types)}"
        )


class ProcessingError(Exception):
    """Raised when document processing fails."""
    pass


class EnvironmentError(Exception):
    """Raised when component is run on wrong environment."""

    def __init__(self):
        super().__init__(
            "DocumentProcessor can ONLY run on Processing Server. "
            "Set PROCESSING_SERVER=true environment variable."
        )


@dataclass
class DocumentMetadata:
    """Metadata for uploaded documents."""
    id: uuid.UUID
    user_id: int
    filename: str
    file_type: str  # 'pdf', 'text'
    upload_timestamp: datetime
    detected_languages: List[str]  # ['ko', 'en', 'zh', etc.]
    file_size: int
    page_count: Optional[int] = None


@dataclass
class Chunk:
    """Text chunk with metadata."""
    id: uuid.UUID
    document_id: uuid.UUID
    user_id: int
    chunk_index: int
    text_content: str
    languages: List[str]
    char_start: int
    char_end: int
    created_at: datetime


@dataclass
class ProcessingResult:
    """Result of document processing."""
    document_id: uuid.UUID
    user_id: int
    chunks: List[Chunk]
    detected_languages: List[str]
    processing_time: float
    errors: List[str]
    metadata: DocumentMetadata


class DocumentProcessor:
    """
    Processes documents with multilingual support and user isolation.

    Supports PDF, plain text, and image files. Image files and image-based
    PDFs (scanned documents with no selectable text) are processed via the
    VisionProcessor which calls an Ollama vision model.

    CRITICAL: This component runs ONLY on the Processing Server (RTX 4080 PC).
    It must NEVER run on the Raspberry Pi.
    """

    IMAGE_FORMATS = ['jpg', 'jpeg', 'png', 'gif', 'webp', 'bmp', 'tiff']
    TEXT_FORMATS = ['text', 'txt']
    PDF_FORMATS = ['pdf']
    SUPPORTED_FORMATS = PDF_FORMATS + TEXT_FORMATS + IMAGE_FORMATS

    # PDFs with fewer average chars per page are treated as image-based
    _IMAGE_PDF_THRESHOLD = 50

    def __init__(self, text_analyzer: Optional[TextAnalyzer] = None):
        """
        Initialize DocumentProcessor.

        Args:
            text_analyzer: TextAnalyzer instance for language detection

        Raises:
            EnvironmentError: If not running on Processing Server
        """
        if not self._is_processing_server():
            raise EnvironmentError()

        self.text_analyzer = text_analyzer or TextAnalyzer()
        self._vision: Optional[VisionProcessor] = None  # created lazily

        logger.info("DocumentProcessor initialized on Processing Server")

    def _get_vision(self) -> VisionProcessor:
        """Return a cached VisionProcessor, creating it on first use."""
        if self._vision is None:
            self._vision = VisionProcessor()
        return self._vision

    def _is_processing_server(self) -> bool:
        return os.getenv('PROCESSING_SERVER', '').lower() == 'true'

    def process_file(
        self,
        file_path: str,
        file_type: str,
        user_id: int,
        chunk_size: int = 500,
        overlap: int = 50
    ) -> ProcessingResult:
        """
        Process a document file and return chunks with metadata.

        Args:
            file_path: Path to the document file
            file_type: Type of file ('pdf' or 'text'/'txt')
            user_id: ID of the user uploading the document (1, 2, or 3)
            chunk_size: Target chunk size in characters (default: 500)
            overlap: Overlap between chunks in characters (default: 50)

        Returns:
            ProcessingResult containing chunks, metadata, and detected languages

        Raises:
            UnsupportedFormatError: If file format is not supported
            ProcessingError: If extraction fails
            InvalidUserError: If user_id is not 1, 2, or 3
        """
        start_time = datetime.now()
        errors = []

        validate_user_id(user_id)

        file_type_lower = file_type.lower()
        if file_type_lower not in self.SUPPORTED_FORMATS:
            raise UnsupportedFormatError(file_type, self.SUPPORTED_FORMATS)

        try:
            if file_type_lower in self.PDF_FORMATS:
                text_content = self._extract_pdf_text(file_path)
            elif file_type_lower in self.TEXT_FORMATS:
                text_content = self._extract_text_file(file_path)
            elif file_type_lower in self.IMAGE_FORMATS:
                text_content = self._extract_image_text(file_path)
            else:
                raise UnsupportedFormatError(file_type, self.SUPPORTED_FORMATS)
        except (ProcessingError, UnsupportedFormatError):
            raise
        except Exception as e:
            logger.error(f"Text extraction failed for {file_path}: {e}")
            raise ProcessingError(f"Failed to extract text from {file_type} file: {e}")

        detected_languages = self._detect_languages(text_content)

        document_id = uuid.uuid4()
        file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0

        metadata = DocumentMetadata(
            id=document_id,
            user_id=user_id,
            filename=os.path.basename(file_path),
            file_type=file_type_lower,
            upload_timestamp=datetime.now(),
            detected_languages=detected_languages,
            file_size=file_size
        )

        chunks = self.chunk_text(
            text=text_content,
            languages=detected_languages,
            user_id=user_id,
            document_id=document_id,
            chunk_size=chunk_size,
            overlap=overlap
        )

        processing_time = (datetime.now() - start_time).total_seconds()

        return ProcessingResult(
            document_id=document_id,
            user_id=user_id,
            chunks=chunks,
            detected_languages=detected_languages,
            processing_time=processing_time,
            errors=errors,
            metadata=metadata
        )

    def _extract_pdf_text(self, file_path: str) -> str:
        """
        Extract text from a PDF.

        Strategy:
          1. Try pdfplumber, fall back to PyPDF2 for selectable text.
          2. If the result is empty or sparse (< threshold chars/page),
             treat the PDF as image-based and run it through VisionProcessor
             page-by-page (each page rendered to a PNG via pdf2image).

        Args:
            file_path: Path to PDF file.

        Returns:
            Extracted text content.

        Raises:
            ProcessingError: If all extraction methods fail.
        """
        text_content = ""
        page_count = 0

        # --- Step 1: try selectable-text extraction ---
        try:
            with pdfplumber.open(file_path) as pdf:
                page_count = len(pdf.pages)
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_content += page_text + "\n"
        except Exception as e:
            logger.warning(f"pdfplumber failed for {file_path}, trying PyPDF2: {e}")
            try:
                with open(file_path, "rb") as fh:
                    reader = PyPDF2.PdfReader(fh)
                    page_count = len(reader.pages)
                    for page in reader.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text_content += page_text + "\n"
            except Exception as e2:
                logger.error(f"PyPDF2 also failed: {e2}")
                # Don't raise yet — fall through to vision path

        text_stripped = text_content.strip()
        avg_chars = len(text_stripped) / page_count if page_count > 0 else 0

        if text_stripped and avg_chars >= self._IMAGE_PDF_THRESHOLD:
            logger.info(
                f"PDF text extraction: {len(text_stripped)} chars, "
                f"{avg_chars:.0f} chars/page ({page_count} pages)"
            )
            return text_content

        # --- Step 2: image-based PDF — render pages and run vision ---
        logger.info(
            f"PDF has insufficient text ({avg_chars:.0f} chars/page). "
            f"Falling back to vision extraction."
        )
        return self._extract_pdf_via_vision(file_path)

    def _extract_pdf_via_vision(self, file_path: str) -> str:
        """
        Render each PDF page to a PNG and extract text with the vision model.

        Requires the `pdf2image` package (and poppler on the system PATH).
        """
        try:
            from pdf2image import convert_from_path
        except ImportError:
            raise ProcessingError(
                "pdf2image is not installed. Run: pip install pdf2image. "
                "Also ensure poppler is on your PATH."
            )

        import tempfile

        try:
            images = convert_from_path(file_path, dpi=200)
        except Exception as e:
            raise ProcessingError(f"Failed to render PDF pages to images: {e}")

        vision = self._get_vision()
        parts = []

        with tempfile.TemporaryDirectory() as tmpdir:
            for i, img in enumerate(images):
                img_path = os.path.join(tmpdir, f"page_{i}.png")
                img.save(img_path, "PNG")
                try:
                    text = vision.extract_text(img_path)
                    if text:
                        parts.append(text)
                except VisionError as e:
                    logger.warning(f"Vision failed on page {i} of {file_path}: {e}")

        if not parts:
            raise ProcessingError(
                "Vision model could not extract any text from this PDF. "
                "The document may contain no readable text."
            )

        result = "\n\n".join(parts)
        logger.info(f"Vision PDF extraction: {len(result)} chars from {len(images)} pages")
        return result

    def _extract_image_text(self, file_path: str) -> str:
        """
        Extract text from a standalone image file via the vision model.

        Args:
            file_path: Path to an image file.

        Returns:
            Extracted text.

        Raises:
            ProcessingError: If vision extraction fails or yields nothing.
        """
        vision = self._get_vision()
        try:
            text = vision.extract_text(file_path)
        except VisionError as e:
            raise ProcessingError(f"Vision extraction failed: {e}")

        if not text:
            raise ProcessingError(
                "No text found in this image. "
                "The image may contain no readable text."
            )

        return text

    def _extract_text_file(self, file_path: str) -> str:
        """
        Read text file with UTF-8 encoding.

        Args:
            file_path: Path to text file

        Returns:
            File content

        Raises:
            ProcessingError: If reading fails
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                text_content = file.read()

            if not text_content.strip():
                raise ProcessingError("Text file is empty")

            return text_content

        except UnicodeDecodeError as e:
            logger.error(f"UTF-8 decoding failed for {file_path}: {e}")
            raise ProcessingError(f"Failed to decode text file as UTF-8: {e}")
        except Exception as e:
            logger.error(f"Failed to read text file {file_path}: {e}")
            raise ProcessingError(f"Failed to read text file: {e}")

    def _detect_languages(self, text: str) -> List[str]:
        """Detect languages in text content."""
        language_info = self.text_analyzer.detect_languages(text)
        languages = list(set(info.language_code for info in language_info))

        if not languages:
            languages = ['en']

        return languages

    def chunk_text(
        self,
        text: str,
        languages: List[str],
        user_id: int,
        document_id: Optional[uuid.UUID] = None,
        chunk_size: int = 500,
        overlap: int = 50
    ) -> List[Chunk]:
        """
        Split text into chunks with language awareness and user_id.

        Uses character-based sizing (not bytes) to avoid splitting multi-byte
        characters. Integrates with TextAnalyzer for language boundary detection.

        Args:
            text: Text content to chunk
            languages: Detected languages in the text
            user_id: ID of the user who owns this document
            document_id: Optional document ID (generates new UUID if not provided)
            chunk_size: Target chunk size in characters (default: 500)
            overlap: Overlap between chunks in characters (default: 50)

        Returns:
            List of Chunk objects with text, metadata, and user_id

        Raises:
            InvalidUserError: If user_id is not 1, 2, or 3
        """
        validate_user_id(user_id)

        if document_id is None:
            document_id = uuid.uuid4()

        chunks = []
        text_length = len(text)

        if text_length == 0:
            return chunks

        boundaries = self.text_analyzer.find_language_boundaries(text)
        boundary_positions = set(b.position for b in boundaries)

        chunk_index = 0
        start = 0

        while start < text_length:
            end = min(start + chunk_size, text_length)

            if end < text_length:
                search_start = max(start, end - 50)

                best_break = end
                for i in range(end, search_start, -1):
                    if text[i-1:i] in ['.', '!', '?', '\n', '。', '！', '？']:
                        best_break = i
                        break
                    if i in boundary_positions:
                        best_break = i
                        break

                end = best_break

            chunk_text = text[start:end]

            chunk = Chunk(
                id=uuid.uuid4(),
                document_id=document_id,
                user_id=user_id,
                chunk_index=chunk_index,
                text_content=chunk_text,
                languages=languages,
                char_start=start,
                char_end=end,
                created_at=datetime.now()
            )

            chunks.append(chunk)

            next_start = end - overlap

            if next_start <= start or end >= text_length:
                break

            start = next_start
            chunk_index += 1

        logger.info(
            f"Created {len(chunks)} chunks for user {user_id}, "
            f"document {document_id}, text length {text_length} chars"
        )

        return chunks
