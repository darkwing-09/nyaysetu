"""
NyayaSetu OCR Service — Extract text from images/PDFs using EasyOCR.
No system dependencies needed (unlike Tesseract).
"""
import os
import re
import logging
import tempfile
from PIL import Image

logger = logging.getLogger(__name__)

_reader = None


def _get_reader():
    """Lazy-load EasyOCR reader (heavy model, load once)."""
    global _reader
    if _reader is None:
        import easyocr
        logger.info("Loading EasyOCR model (first time may download)...")
        _reader = easyocr.Reader(["en"], gpu=False)
        logger.info("EasyOCR model loaded.")
    return _reader


def _clean_text(raw_text: str) -> str:
    """Normalize and clean OCR-extracted text."""
    text = re.sub(r'\s+', ' ', raw_text).strip()
    text = re.sub(r'[^\w\s.,;:!?@#$%&*()\-/\'"]+', '', text)
    return text


def _try_extract_location(text: str) -> str | None:
    """Attempt to extract location from text using common patterns."""
    patterns = [
        r'(?:at|in|near|from)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
        r'(?:district|city|village|town)\s*[:\-]?\s*([A-Z][a-zA-Z\s]+)',
        r'(?:police\s+station)\s*[:\-]?\s*([A-Z][a-zA-Z\s]+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(1).strip()
    return None


async def extract_text_from_image(file_bytes: bytes, filename: str) -> dict:
    """
    Extract text from an image file.
    Returns dict with 'text', 'location' (if detectable), 'confidence'.
    """
    try:
        ext = os.path.splitext(filename)[1].lower()
        if ext not in ['.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.webp']:
            return {
                "success": False,
                "error": f"Unsupported image format: {ext}. Use PNG, JPG, BMP, TIFF, or WEBP.",
                "text": "",
                "location": None
            }

        # Write to temp file for EasyOCR
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name

        try:
            reader = _get_reader()
            results = reader.readtext(tmp_path)

            if not results:
                return {
                    "success": False,
                    "error": "No text detected in image.",
                    "text": "",
                    "location": None
                }

            raw_texts = [r[1] for r in results]
            confidences = [r[2] for r in results]
            raw_text = " ".join(raw_texts)
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0

            cleaned = _clean_text(raw_text)
            location = _try_extract_location(cleaned)

            return {
                "success": True,
                "text": cleaned,
                "location": location,
                "confidence": round(avg_confidence, 2),
                "raw_segments": len(results)
            }

        finally:
            os.unlink(tmp_path)

    except Exception as e:
        logger.error(f"OCR extraction failed: {e}")
        return {
            "success": False,
            "error": f"OCR processing failed: {type(e).__name__}: {str(e)}",
            "text": "",
            "location": None
        }
