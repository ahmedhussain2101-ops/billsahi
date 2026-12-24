"""Claude Haiku reader — turns a photo or PDF of a bill into `BillData`.

Uses the Messages API directly over HTTP (no SDK required).  The model is given
one job only: transcription into a strict schema, with an honest confidence for
every field.  If it is unavailable for any reason, the caller falls back to OCR
or to manual entry — the product never depends on a network call to work.
"""

from __future__ import annotations

import base64
import json
import os
from typing import Any, Optional

import httpx

from ..schemas import BillData, ExtractionResult, FieldConfidence
from .prompt import METER_PHOTO_PROMPT, SYSTEM_PROMPT, USER_PROMPT

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = os.getenv("BILLSAHI_CLAUDE_MODEL", "claude-haiku-5-5")
API_VERSION = "2023-06-01"
TIMEOUT = 60.0


def api_key() -> Optional[str]:
    return os.getenv("ANTHROPIC_API_KEY") or os.getenv("BILLSAHI_ANTHROPIC_API_KEY")


def is_enabled() -> bool:
    return bool(api_key())


def model_id() -> str:
    return os.getenv("BILLSAHI_CLAUDE_MODEL", DEFAULT_MODEL)


def _media_type(filename: str, content: bytes) -> str:
    lower = (filename or "").lower()
    if lower.endswith(".png") or content[:4] == b"\x89PNG":
        return "image/png"
    if lower.endswith(".webp") or content[8:12] == b"WEBP":
        return "image/webp"
    if lower.endswith(".gif") or content[:3] == b"GIF":
        return "image/gif"
    if lower.endswith(".pdf") or content[:5] == b"%PDF-":
        return "application/pdf"
    return "image/jpeg"


def _extract_json(text: str) -> dict[str, Any]:
    """The model is asked for bare JSON; be forgiving if it adds a fence."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in model response")
    return json.loads(text[start:end + 1])


def _sanitise_fields(raw: dict[str, Any]) -> tuple[BillData, list[str]]:
    """Drop anything the schema does not know, so a stray key can never break us."""
    allowed = set(BillData.model_fields.keys())
    clean = {k: v for k, v in raw.items() if k in allowed}
    dropped = [k for k in raw if k not in allowed]
    try:
        return BillData(**clean), dropped
    except Exception:
        # fall back field by field so one bad value does not lose the whole read
        good: dict[str, Any] = {}
        for k, v in clean.items():
            try:
                BillData(**{k: v})
                good[k] = v
            except Exception:
                dropped.append(k)
        return BillData(**good), dropped


def read_bill(filename: str, content: bytes) -> ExtractionResult:
    media = _media_type(filename, content)
    payload = {
        "model": model_id(),
        "max_tokens": 2000,
        "system": SYSTEM_PROMPT,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "document" if media == "application/pdf" else "image",
                        "source": {
                            "type": "base64",
                            "media_type": media,
                            "data": base64.b64encode(content).decode("ascii"),
                        },
                    },
                    {"type": "text", "text": USER_PROMPT},
                ],
            }
        ],
    }
    headers = {
        "x-api-key": api_key() or "",
        "anthropic-version": API_VERSION,
        "content-type": "application/json",
    }
    resp = httpx.post(API_URL, headers=headers, json=payload, timeout=TIMEOUT)
    resp.raise_for_status()
    body = resp.json()
    text = "".join(block.get("text", "") for block in body.get("content", []) if block.get("type") == "text")
    data = _extract_json(text)

    fields, dropped = _sanitise_fields(data.get("fields", {}) or {})
    confidence = {k: float(v) for k, v in (data.get("confidence") or {}).items()
                  if isinstance(v, (int, float))}
    warnings = list(data.get("warnings") or [])
    if dropped:
        warnings.append(f"Ignored unrecognised keys from the reader: {', '.join(dropped)}")

    return ExtractionResult(
        fields=fields,
        confidence=FieldConfidence(values=confidence),
        source="claude",
        source_detail=f"read by {model_id()}",
        model_id=model_id(),
        warnings=warnings,
        unreadable_fields=list(data.get("unreadable_fields") or []),
    )


def read_meter_photo(filename: str, content: bytes) -> dict[str, Any]:
    """Read the household's own meter photograph (optional evidence)."""
    media = _media_type(filename, content)
    payload = {
        "model": model_id(),
        "max_tokens": 400,
        "system": "You read electricity meters. Return JSON only.",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image",
                     "source": {"type": "base64", "media_type": media,
                                "data": base64.b64encode(content).decode("ascii")}},
                    {"type": "text", "text": METER_PHOTO_PROMPT},
                ],
            }
        ],
    }
    headers = {"x-api-key": api_key() or "", "anthropic-version": API_VERSION,
               "content-type": "application/json"}
    resp = httpx.post(API_URL, headers=headers, json=payload, timeout=TIMEOUT)
    resp.raise_for_status()
    body = resp.json()
    text = "".join(b.get("text", "") for b in body.get("content", []) if b.get("type") == "text")
    return _extract_json(text)
