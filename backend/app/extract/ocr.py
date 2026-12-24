"""Local OCR + PDF text extraction — the readers that work with no AI and no key."""

from __future__ import annotations

import io
import os
from typing import Optional

from ..schemas import BillData, ExtractionResult, FieldConfidence
from . import parser

_ocr_engine = None
_ocr_failed = False


def ocr_available() -> bool:
    if os.getenv("BILLSAHI_DISABLE_OCR") == "1":
        return False
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return True
    except Exception:
        return False


def _engine():
    global _ocr_engine, _ocr_failed
    if _ocr_engine is None and not _ocr_failed:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _ocr_engine = RapidOCR()
        except Exception:
            _ocr_failed = True
            raise
    return _ocr_engine


def preprocess_image(image):
    """Makes a phone photograph of a bill readable.

    Real photos of electricity bills are taken indoors, at an angle, under a bulb,
    on paper that has been in a pocket. Greyscale, autocontrast and a mild sharpen
    consistently recover text that raw OCR misses."""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps

    image = ImageOps.exif_transpose(image)          # respect the phone's rotation flag
    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    grey = ImageOps.grayscale(image)
    grey = ImageOps.autocontrast(grey, cutoff=2)    # recover a dim or blown-out photo
    grey = ImageEnhance.Sharpness(grey).enhance(1.6)
    # upscale small photos — phone photos of bills are often low resolution
    if min(grey.size) < 1100:
        scale = 1100 / min(grey.size)
        grey = grey.resize((int(grey.width * scale), int(grey.height * scale)), Image.LANCZOS)
    return grey.convert("RGB")


def ocr_image_to_text(content: bytes) -> tuple[str, float]:
    """Returns (text, mean confidence 0-1)."""
    from PIL import Image
    import numpy as np

    image = preprocess_image(Image.open(io.BytesIO(content)))
    result, _ = _engine()(np.array(image))
    if not result:
        return "", 0.0
    lines, scores = [], []
    for item in result:
        # RapidOCR returns [box, text, score]
        try:
            lines.append(str(item[1]))
            scores.append(float(item[2]))
        except Exception:
            continue
    return "\n".join(lines), (sum(scores) / len(scores) if scores else 0.0)


def pdf_to_text(content: bytes) -> str:
    text = ""
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            text = "\n".join((page.extract_text() or "") for page in pdf.pages)
    except Exception:
        text = ""
    if len(text.strip()) < 40:
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(content))
            text = "\n".join((p.extract_text() or "") for p in reader.pages)
        except Exception:
            pass
    return text


def read_image_ocr(content: bytes) -> ExtractionResult:
    if not ocr_available():
        raise RuntimeError("Local OCR is not installed. Install it with: pip install rapidocr-onnxruntime")
    text, score = ocr_image_to_text(content)
    if len(text.strip()) < 20:
        return ExtractionResult(
            fields=BillData(),
            source="ocr_image",
            source_detail="local OCR found no readable text",
            warnings=["No text could be read from this photo. Try more light, hold the camera straight above the "
                      "bill, or type the six key fields by hand."],
            raw_text_preview=text[:800],
        )
    fields, confidence, warnings = parser.parse_bill_text(text)
    # OCR text is never as trustworthy as a clean digital read — shade the confidences
    scaled = {k: round(min(v, max(0.35, score)) * 0.95, 2) for k, v in confidence.values.items()}
    low = [k for k, v in scaled.items() if v < 0.75]
    return ExtractionResult(
        fields=fields,
        confidence=FieldConfidence(values=scaled),
        source="ocr_image",
        source_detail=f"local OCR (mean word confidence {score:.2f}) + deterministic label parser",
        warnings=warnings,
        unreadable_fields=[k for k in ("units_billed", "total_payable", "reading_date_current")
                           if getattr(fields, k, None) is None],
        raw_text_preview=text[:2000],
    )


def read_pdf_text(content: bytes) -> ExtractionResult:
    text = pdf_to_text(content)
    if len(text.strip()) < 40:
        raise RuntimeError("This PDF has no text layer — it is probably a scan. Upload a photo, or type the fields.")
    fields, confidence, warnings = parser.parse_bill_text(text)
    return ExtractionResult(
        fields=fields,
        confidence=confidence,
        source="pdf_text",
        source_detail="PDF text layer + deterministic label parser",
        warnings=warnings,
        unreadable_fields=[k for k in ("units_billed", "total_payable", "reading_date_current")
                           if getattr(fields, k, None) is None],
        raw_text_preview=text[:2000],
    )
