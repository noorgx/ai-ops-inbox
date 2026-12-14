"""Attachment text: PDF text layer first (pypdf); scanned PDFs and images go through Tesseract."""
from __future__ import annotations

import io

import pytesseract
from pdf2image import convert_from_bytes
from PIL import Image, ImageOps
from pypdf import PdfReader

MIN_TEXT = 40  # characters; below this a PDF page is treated as a scan


def _ocr(image: Image.Image) -> str:
    gray = ImageOps.autocontrast(ImageOps.grayscale(image))
    # --psm 6: a single uniform block of text, which suits invoices and forms.
    return pytesseract.image_to_string(gray, config="--psm 6")


def text_from_attachment(filename: str, data: bytes) -> tuple[str, str]:
    """Returns (text, method) where method is pdf-text, pdf-ocr or image-ocr."""
    name = filename.lower()
    if name.endswith(".pdf"):
        text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages).strip()
        if len(text) >= MIN_TEXT:
            return text, "pdf-text"
        pages = convert_from_bytes(data, dpi=300)
        return "\n".join(_ocr(p) for p in pages).strip(), "pdf-ocr"
    if name.endswith((".png", ".jpg", ".jpeg", ".tif", ".tiff")):
        return _ocr(Image.open(io.BytesIO(data))).strip(), "image-ocr"
    if name.endswith((".txt", ".csv")):
        return data.decode("utf-8", "replace"), "text"
    return "", "unsupported"
