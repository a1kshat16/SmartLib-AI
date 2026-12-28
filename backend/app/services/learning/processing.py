"""Bounded PDF extraction and single-image OCR; no cloud processing here."""

import hashlib
from io import BytesIO

import fitz
import pytesseract
from fastapi import HTTPException
from PIL import Image, ImageOps, UnidentifiedImageError

from backend.app.core.config import settings

Image.MAX_IMAGE_PIXELS = 30_000_000


def normalize_photo(payload: bytes) -> bytes:
    try:
        with Image.open(BytesIO(payload)) as original:
            if original.format not in {"JPEG", "PNG", "WEBP"}:
                raise ValueError("Unsupported image")
            if original.width * original.height > 24_000_000:
                raise ValueError("Image is too large")
            image = ImageOps.exif_transpose(original).convert("RGB")
            image.thumbnail((2600, 2600))
            target = BytesIO()
            image.save(target, "JPEG", quality=91)
            return target.getvalue()
    except (
        OSError,
        UnidentifiedImageError,
        ValueError,
        Image.DecompressionBombError,
    ) as exc:
        raise HTTPException(
            400, "Upload one valid JPEG, PNG or WebP page photo (max 24 megapixels)."
        ) from exc


def ocr_photo(payload: bytes) -> str:
    if settings.TESSERACT_CMD:
        pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
    try:
        with Image.open(BytesIO(payload)) as image:
            gray = ImageOps.autocontrast(ImageOps.grayscale(image))
            return pytesseract.image_to_string(
                gray, config="--psm 6", timeout=30
            ).strip()
    except (
        pytesseract.TesseractNotFoundError,
        pytesseract.TesseractError,
        RuntimeError,
    ) as exc:
        raise HTTPException(
            503,
            "Local OCR is unavailable. Install Tesseract or configure a vision model.",
        ) from exc


def extract_pdf(payload: bytes) -> list[dict]:
    if not payload.startswith(b"%PDF-"):
        raise HTTPException(400, "Only valid PDF files are supported.")
    try:
        with fitz.open(stream=payload, filetype="pdf") as document:
            if document.needs_pass:
                raise HTTPException(400, "Password-protected PDFs are not supported.")
            if not 1 <= len(document) <= settings.AI_MAX_PDF_PAGES:
                raise HTTPException(
                    400, f"PDF must contain 1–{settings.AI_MAX_PDF_PAGES} pages."
                )
            result = []
            scanned = 0
            for i, page in enumerate(document, 1):
                text = page.get_text("text").strip()
                used_ocr = len(text) < 30
                if used_ocr:
                    scanned += 1
                    if scanned > settings.AI_MAX_SCANNED_PAGES:
                        raise HTTPException(
                            400,
                            "Too many scanned pages for synchronous OCR. Split the PDF.",
                        )
                    # Bound rendering to approximately 2000 pixels on the longest side.
                    scale = min(2.5, 2000 / max(1, page.rect.width, page.rect.height))
                    text = ocr_photo(
                        page.get_pixmap(
                            matrix=fitz.Matrix(scale, scale), alpha=False
                        ).tobytes("png")
                    )
                result.append({"number": i, "text": text[:60000], "ocr": used_ocr})
            if not any(page["text"].strip() for page in result):
                raise HTTPException(400, "No readable text was extracted.")
            return result
    except HTTPException:
        raise
    except (ValueError, RuntimeError, OSError) as exc:
        raise HTTPException(400, "The PDF could not be processed.") from exc


def chunks(text: str, size: int = 320, overlap: int = 50):
    words = text.split()
    for start in range(0, len(words), size - overlap):
        group = words[start : start + size]
        if group:
            content = " ".join(group)
            yield content, len(group), hashlib.sha256(content.encode()).hexdigest()
        if start + size >= len(words):
            break
