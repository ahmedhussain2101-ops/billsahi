"""LESCO reference number decoding.

What this module will and will not claim
----------------------------------------
Five published guides agree on the *outer* facts about a LESCO reference number,
so those are decoded and relied on here:

    * it is 14 digits, printed top-left under "REFERENCE NO";
    * it is often printed in groups, e.g.  `10 11251 0994700 U`;
    * a trailing letter follows it — **U for urban, R for rural**;
    * a separate **Consumer ID** (usually 7 digits) is printed just below it;
    * the number is permanent for the connection.

The same five guides **disagree** about what the individual digit groups mean —
one says digits 1–2 are the sub-division code, another says they are the batch
and that 3–6 are the sub-division code, a third gives a different split again.
None of them is LESCO or NEPRA.

So this module does **not** assert an internal breakdown. It returns the group
boundaries as printed, labels the internal interpretation as unverified, and
reads the sub-division **name** from the bill itself, which is both correct and
what a complaint actually needs: the name of the office it must be addressed to.

Getting this wrong would mean a household addressing a complaint to the wrong
office on the strength of a guess, which is worse than not offering the feature.
"""

from __future__ import annotations

import re
from typing import Any, Optional

DIGIT_COUNT = 14
URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

# LESCO's official duplicate-bill portal, operated by PITC
DUPLICATE_BILL_URL = "https://bill.pitc.com.pk/lescobill"
DUPLICATE_BILL_LABEL = "bill.pitc.com.pk/lescobill"


def _normalise(raw: str) -> str:
    return str(raw or "").translate(URDU_DIGITS).upper().strip()


def decode_reference(raw: Optional[str]) -> dict[str, Any]:
    """Everything that can be said honestly about a LESCO reference number."""
    if not raw:
        return {"ok": False, "reason": "No reference number was read."}

    text = _normalise(raw)
    suffix_match = re.search(r"([A-Z])\s*$", text)
    suffix = suffix_match.group(1) if suffix_match else None
    digits = re.sub(r"\D", "", text)

    out: dict[str, Any] = {
        "ok": True,
        "input": str(raw).strip(),
        "digits": digits,
        "digit_count": len(digits),
        "suffix": suffix,
        "expected_digit_count": DIGIT_COUNT,
        "duplicate_bill_url": DUPLICATE_BILL_URL,
    }

    # --- urban / rural: the part every source agrees on ---------------------
    if suffix == "U":
        out["connection_class"] = "urban"
        out["connection_class_ur"] = "شہری"
        out["connection_class_note"] = "The trailing U means an urban connection."
    elif suffix == "R":
        out["connection_class"] = "rural"
        out["connection_class_ur"] = "دیہی"
        out["connection_class_note"] = "The trailing R means a rural connection."
    else:
        out["connection_class"] = None
        out["connection_class_ur"] = None
        out["connection_class_note"] = (
            "No U or R was read. LESCO prints this letter after the number and asks for it on its bill portal, "
            "so it is worth checking the bill."
        )

    # --- validity: catches an OCR misread before it reaches a complaint -----
    if len(digits) == DIGIT_COUNT:
        out["valid_format"] = True
        out["printed_groups"] = f"{digits[:2]} {digits[2:7]} {digits[7:]}"
        out["format_note"] = "14 digits — the correct length for a LESCO reference number."
        out["format_note_ur"] = "14 ہندسے — لیسکو ریفرنس نمبر کی درست لمبائی۔"
    else:
        out["valid_format"] = False
        out["printed_groups"] = None
        out["format_note"] = (
            f"This has {len(digits)} digits. A LESCO reference number has exactly {DIGIT_COUNT}, so this was "
            f"probably misread. Please check it against the printed bill before filing anything."
        )
        out["format_note_ur"] = (
            f"اس میں {len(digits)} ہندسے ہیں۔ لیسکو ریفرنس نمبر کے {DIGIT_COUNT} ہندسے ہوتے ہیں، اس لیے یہ غلط "
            f"پڑھا گیا ہو سکتا ہے۔ شکایت درج کروانے سے پہلے اصل بل سے ملائیں۔"
        )

    # --- the internal breakdown: offered, but clearly marked unverified -----
    out["internal_breakdown"] = {
        "verified": False,
        "note": (
            "Published guides disagree about what the digit groups inside a LESCO reference number mean, and "
            "none of them is LESCO or NEPRA. BillSahi therefore does not use the digits to decide anything. "
            "The sub-division office is read from the name printed on your own bill instead."
        ),
        "note_ur": (
            "شائع شدہ رہنمائی کتابوں میں لیسکو ریفرنس نمبر کے ہندسوں کے مفہوم پر اختلاف ہے، اور کوئی بھی لیسکو یا "
            "نیپرا کی نہیں۔ اس لیے بل ساہی ہندسوں کی بنیاد پر کوئی فیصلہ نہیں کرتا۔ سب ڈویژن دفتر کا نام آپ کے "
            "اپنے بل پر درج نام سے پڑھا جاتا ہے۔"
        ),
    }
    return out


def is_valid_reference(raw: Optional[str]) -> bool:
    return bool(decode_reference(raw).get("valid_format"))


def complaint_addressee(sub_division: Optional[str], utility: str = "LESCO") -> str:
    """Who a complaint should be addressed to, using what the bill itself prints."""
    if sub_division:
        return f"The Sub-divisional Officer, {sub_division} subdivision, {utility}"
    return f"The Director Customer Services, {utility}"


def complaint_addressee_ur(sub_division: Optional[str], utility: str = "لیسکو") -> str:
    if sub_division:
        return f"سب ڈویژنل آفیسر، سب ڈویژن {sub_division}، {utility}"
    return f"ڈائریکٹر کسٹمر سروسز، {utility}"
