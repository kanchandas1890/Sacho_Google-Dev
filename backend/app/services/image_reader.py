"""
Image validation, resizing, and text extraction (NVIDIA Vision + Tesseract OCR fallback)
for Sacho?. Never writes uploaded image bytes to disk.
"""

import base64
import io
import logging
import os
from typing import Optional, Tuple

from PIL import Image, UnidentifiedImageError
import pytesseract

from app.agents.gemini_client import get_ai_client
from app.config import settings

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_IMAGE_DIMENSION = 1600


class ImageValidationError(ValueError):
    """Raised when an uploaded image fails size, magic-byte, or decoding checks."""


class ImageReadError(RuntimeError):
    """Raised when no readable text can be extracted or OCR/vision is unavailable."""


def detect_image_mime(data: bytes) -> Optional[str]:
    """Detect JPEG, PNG, or WebP strictly from magic bytes."""
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def validate_and_prepare_image(raw_bytes: bytes) -> Tuple[Image.Image, bytes, str]:
    """
    Validate size and magic bytes, decode with Pillow, and resize large images in memory.
    Returns (pil_image, normalized_bytes, mime_type).
    """
    if not raw_bytes:
        raise ImageValidationError("Uploaded image file is empty.")
    if len(raw_bytes) > MAX_IMAGE_BYTES:
        raise ImageValidationError("Image exceeds the 5 MB maximum size limit.")

    mime_type = detect_image_mime(raw_bytes)
    if not mime_type:
        raise ImageValidationError(
            "Unsupported or invalid image file. Only genuine JPEG, PNG, and WebP images are accepted."
        )

    try:
        img = Image.open(io.BytesIO(raw_bytes))
        img.load()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageValidationError("Uploaded file could not be decoded as a valid image.") from exc

    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGB")

    # Resize large images while preserving aspect ratio
    if max(img.size) > MAX_IMAGE_DIMENSION:
        img.thumbnail((MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION), Image.Resampling.LANCZOS)

    out_buf = io.BytesIO()
    if mime_type == "image/jpeg":
        if img.mode == "RGBA":
            img = img.convert("RGB")
        img.save(out_buf, format="JPEG", quality=90)
    elif mime_type == "image/webp":
        img.save(out_buf, format="WEBP", quality=90)
    else:
        img.save(out_buf, format="PNG")

    return img, out_buf.getvalue(), mime_type


def _read_with_nvidia_vision(image_bytes: bytes, mime_type: str) -> Optional[str]:
    """Option A: Transcribe visible text and add one CONTEXT line using NVIDIA_VISION_MODEL."""
    vision_model = (os.getenv("NVIDIA_VISION_MODEL") or settings.NVIDIA_VISION_MODEL or "").strip()
    if not vision_model:
        return None

    api_key = (os.getenv("NVIDIA_API_KEY") or settings.NVIDIA_API_KEY or "").strip()
    if not api_key:
        return None

    b64 = base64.b64encode(image_bytes).decode("ascii")
    data_uri = f"data:{mime_type};base64,{b64}"

    prompt = (
        "Transcribe ALL visible text in this image exactly as written (keep Nepali text in Devanagari script, "
        "do not translate). Then add one final line starting with 'CONTEXT: ' briefly describing what kind of "
        "image or screenshot this is (e.g., social media post, news screenshot, notice). "
        "If there is no readable text in the image, respond with exactly: NO_READABLE_TEXT"
    )

    try:
        client = get_ai_client()
        response = client.chat.completions.create(
            model=vision_model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": data_uri}},
                    ],
                }
            ],
            temperature=0.0,
            max_tokens=1500,
        )
        text = (response.choices[0].message.content or "").strip()
        if not text or "NO_READABLE_TEXT" in text:
            return ""
        return text
    except Exception as exc:
        logger.warning("NVIDIA vision extraction failed (%s); falling back to Tesseract OCR.", type(exc).__name__)
        return None


def _read_with_tesseract(img: Image.Image) -> str:
    """Option B: Fallback OCR using pytesseract with Nepali (nep) and English (eng)."""
    try:
        text = pytesseract.image_to_string(img, lang="nep+eng")
        return (text or "").strip()
    except pytesseract.TesseractNotFoundError as exc:
        raise ImageReadError(
            "OCR engine (Tesseract) is not available on the server. Please paste the text instead."
        ) from exc
    except pytesseract.TesseractError as exc:
        logger.warning("Tesseract nep+eng failed (%s); retrying eng only.", type(exc).__name__)
        try:
            text = pytesseract.image_to_string(img, lang="eng")
            return (text or "").strip()
        except Exception as inner_exc:
            raise ImageReadError(
                "Could not read text from the image with OCR. Please paste the text instead."
            ) from inner_exc


def extract_text_from_image(raw_bytes: bytes) -> str:
    """
    Validate, resize, and extract text from an uploaded image (in memory only).
    Tries NVIDIA vision model first if NVIDIA_VISION_MODEL is set, then Tesseract OCR.
    """
    img, normalized_bytes, mime_type = validate_and_prepare_image(raw_bytes)

    vision_text = _read_with_nvidia_vision(normalized_bytes, mime_type)
    if vision_text is not None:
        if not vision_text.strip():
            raise ImageReadError(
                "No readable text was found in the image. Please paste the text instead."
            )
        return vision_text.strip()

    ocr_text = _read_with_tesseract(img)
    if len(ocr_text.strip()) < 3:
        raise ImageReadError(
            "No readable text was found in the image. Please paste the text instead."
        )
    return ocr_text.strip()
