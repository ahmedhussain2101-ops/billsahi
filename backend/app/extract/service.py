"""Chooses a reader, and always degrades gracefully.

Claude -> local OCR -> PDF text -> manual form.  The audit itself never depends on
any of them: six typed fields are enough for every rule in this product to run.
"""

from __future__ import annotations

from typing import Optional

from ..schemas import BillData, ExtractionResult, FieldConfidence
from . import claude, ocr
from .validate import validate_extraction


def extraction_capabilities() -> dict:
    claude_on = claude.is_enabled()
    ocr_on = ocr.ocr_available()
    if claude_on:
        mode = "Claude reads the bill; local OCR and manual entry remain as fallbacks"
    elif ocr_on:
        mode = "Local OCR reads the bill (no API key configured); manual entry always available"
    else:
        mode = "Manual entry only (no API key and no local OCR installed) — every rule still runs"
    return {
        "claude_enabled": claude_on,
        "claude_model": claude.model_id() if claude_on else None,
        "ocr_enabled": ocr_on,
        "pdf_text_enabled": True,
        "manual_entry_enabled": True,
        "mode": mode,
    }


def _is_pdf(filename: str, content: bytes) -> bool:
    return (filename or "").lower().endswith(".pdf") or content[:5] == b"%PDF-"


def extract_from_upload(
    filename: str,
    content: bytes,
    try_claude: bool = True,
) -> ExtractionResult:
    """Read a bill photo or PDF with the best available reader."""
    warnings: list[str] = []
    pdf = _is_pdf(filename, content)

    # 1 — Claude, when a key is configured
    if try_claude and claude.is_enabled():
        try:
            return _validated(claude.read_bill(filename, content))
        except Exception as exc:  # network, quota, bad response — never fatal
            warnings.append(f"The AI reader could not be reached ({type(exc).__name__}); used the local reader instead.")

    # 2 / 3 — deterministic local readers
    try:
        if pdf:
            result = ocr.read_pdf_text(content)
        else:
            result = ocr.read_image_ocr(content)
        result.warnings = warnings + result.warnings
        return _validated(result)
    except RuntimeError as exc:
        # a missing dependency is our problem, not the household's — never show them a pip command
        detail = str(exc)
        if "pip install" in detail or "not installed" in detail:
            warnings.append(
                "This photo could not be read automatically here. Type the six key fields from the bill and the "
                "check will run in full — nothing is lost."
            )
        else:
            warnings.append(detail)
    except Exception:
        # never leak an internal error (tracebacks, object addresses) to a household
        warnings.append(
            "That file could not be opened as a bill. It may be damaged, in an unusual format, or not an "
            "electricity bill. Try a clearer photo or the original PDF — or type the six key fields below."
        )

    # 4 — manual entry always works
    return ExtractionResult(
        fields=BillData(),
        confidence=FieldConfidence(),
        source="manual",
        source_detail="no reader could read this copy — manual entry",
        warnings=warnings + ["Type the six key fields from the bill and the audit will run in full."],
        unreadable_fields=["units_billed", "reading_date_previous", "reading_date_current",
                           "category_applied", "total_payable", "billing_month"],
    )


def _low_confidence_fields(confidence: FieldConfidence, threshold: float = 0.75) -> list[str]:
    return [name for name, value in confidence.values.items() if float(value) < threshold]


def _validated(result: ExtractionResult) -> ExtractionResult:
    """Every reader's output is interrogated before a household ever sees it.

    A misread digit in the wrong place becomes a wrong accusation, so nothing is
    trusted just because a reader returned it."""
    bill, confidence, warnings, derived = validate_extraction(result.fields, result.confidence)
    result.fields = bill
    result.confidence = confidence
    result.warnings = list(result.warnings) + warnings
    result.source_detail = result.source_detail
    for note in derived:
        result.warnings.append(note)
    result.needs_confirmation = _low_confidence_fields(confidence)
    result.unreadable_fields = [
        f for f in ("units_billed", "total_payable", "reading_date_current")
        if getattr(bill, f, None) is None
    ]
    return result
