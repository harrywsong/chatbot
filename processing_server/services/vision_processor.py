"""
Vision Processor — text extraction from images via Ollama vision model.

Runs ONLY on the Processing Server (RTX 4080). Used for:
  - Standalone image files (jpg, png, etc.)
  - Image-based / scanned PDFs that yield no selectable text

Model: qwen2.5vl:7b (default) — strong multilingual vision model with
native support for English, Korean, Japanese, Chinese (including 한자),
and other East Asian scripts.
"""

import base64
import logging
import os

import httpx

logger = logging.getLogger(__name__)


class VisionError(Exception):
    """Raised when vision-based text extraction fails."""
    pass


class VisionProcessor:
    """
    Extracts text from images using an Ollama vision model.

    Designed for multilingual documents — English, Korean, Japanese,
    Chinese (simplified + traditional / 한자), and mixed-language content.
    """

    PROMPT = (
        "Transcribe every piece of text visible in this image exactly as it appears, "
        "including English, Korean (한국어), Japanese (日本語), Chinese characters (漢字/汉字), "
        "numbers, and any other symbols. "
        "Preserve the original order and layout. "
        "Output only the transcribed text — nothing else."
    )

    def __init__(
        self,
        ollama_host: str | None = None,
        vision_model: str | None = None,
        timeout: float = 300.0,
    ):
        self.ollama_host = (
            ollama_host or os.getenv("OLLAMA_HOST", "http://localhost:11434")
        ).rstrip("/")
        self.vision_model = vision_model or os.getenv(
            "OLLAMA_VISION_MODEL", "qwen2.5vl:7b"
        )
        self.timeout = timeout
        logger.info(f"VisionProcessor ready — model: {self.vision_model}")

    def extract_text(self, image_path: str) -> str:
        """
        Return all text visible in *image_path*.

        Args:
            image_path: Absolute path to an image file.

        Returns:
            Extracted text string (may be empty if image has no text).

        Raises:
            VisionError: If the Ollama call fails.
        """
        try:
            with open(image_path, "rb") as fh:
                image_b64 = base64.b64encode(fh.read()).decode()
        except OSError as e:
            raise VisionError(f"Cannot read image file: {e}") from e

        try:
            response = httpx.post(
                f"{self.ollama_host}/api/generate",
                json={
                    "model": self.vision_model,
                    "prompt": self.PROMPT,
                    "images": [image_b64],
                    "stream": False,
                    "options": {"temperature": 0},
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
        except httpx.TimeoutException as e:
            raise VisionError(f"Vision model timed out after {self.timeout}s") from e
        except httpx.HTTPStatusError as e:
            raise VisionError(
                f"Ollama returned {e.response.status_code}: {e.response.text}"
            ) from e
        except httpx.RequestError as e:
            raise VisionError(f"Cannot reach Ollama at {self.ollama_host}: {e}") from e

        text = response.json().get("response", "").strip()

        logger.info(f"Vision extraction: {len(text)} chars from {image_path}")
        return text
