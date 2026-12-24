"""BillSahi — the bill readers.

    AI reads the bill.  Rules make the decision.

Four readers, tried in this order, each falling back to the next:

    1. claude     — Claude Haiku reads the photo or PDF straight into `BillData`
    2. ocr_image  — local OCR (RapidOCR) on a photo, then the deterministic parser
    3. pdf_text   — the PDF's own text layer, then the deterministic parser
    4. manual     — the six-field form, which always works, with or without AI

Whichever reader ran, the output is the same `BillData`, and every field carries
a confidence.  A low-confidence field is never silently trusted: it goes back to
the household to confirm before any verdict is shown.
"""

from __future__ import annotations

from .service import extract_from_upload, extraction_capabilities  # noqa: F401
