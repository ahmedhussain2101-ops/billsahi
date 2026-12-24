"""BillSahi — shared data contracts (Pydantic v2).

The single most important design rule in this project:

    THE MODEL ONLY EXTRACTS FIELDS.  THE RULES MAKE EVERY DECISION.

`BillData` is the *only* thing an AI model is ever asked to produce.  It contains
no verdicts, no opinions, no rupees.  Judgement lives in `app.rules`.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


# --------------------------------------------------------------------------
# enums
# --------------------------------------------------------------------------
class Category(str, Enum):
    LIFELINE = "lifeline"
    PROTECTED = "protected"
    UNPROTECTED = "unprotected"
    UNKNOWN = "unknown"


class CheckStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    WARNING = "warning"
    NEEDS_DATA = "needs_data"
    NOT_APPLICABLE = "not_applicable"


class Verdict(str, Enum):
    VIOLATION_FOUND = "violation_found"
    NO_VIOLATION_FOUND = "no_violation_found"
    NEEDS_MORE_DATA = "needs_more_data"


Confidence = Literal["high", "medium", "low"]


# --------------------------------------------------------------------------
# 1. what is read off the bill  (AI / OCR / manual entry all produce THIS)
# --------------------------------------------------------------------------
class BillData(BaseModel):
    """Fields read from a LESCO bill.  Every field is optional: a bill photo is
    never perfect, and `None` is always better than a guessed number."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # --- identity (personal data — masked everywhere except the filed complaint)
    utility: str = "LESCO"
    reference_number: Optional[str] = None
    consumer_name: Optional[str] = None
    address: Optional[str] = None
    meter_number: Optional[str] = None

    # --- tariff / connection
    consumer_id: Optional[str] = None            # 7-digit ID printed under the reference number
    sub_division: Optional[str] = None           # the LESCO field office named on the bill, e.g. "Ichra"
    connection_class: Optional[Literal["urban", "rural"]] = None   # from the U / R suffix
    tariff_code: Optional[str] = None            # e.g. "A-1a(01)"
    tariff_label: Optional[str] = None           # e.g. "Residential"
    sanctioned_load_kw: Optional[float] = None
    connection_phase: Optional[Literal["single", "three"]] = None
    billing_month: Optional[str] = None          # "Dec-2026"

    # --- readings and dates
    reading_date_previous: Optional[date] = None
    reading_date_current: Optional[date] = None
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    meter_reading_previous: Optional[float] = None
    meter_reading_current: Optional[float] = None
    units_billed: Optional[float] = None
    billing_days_printed: Optional[int] = None

    # --- category status
    category_applied: Category = Category.UNKNOWN
    category_applied_raw: Optional[str] = None   # exactly as printed
    lifeline_eligible: Optional[bool] = None
    protected_eligible: Optional[bool] = None
    units_history_last6: Optional[list[float]] = None   # most recent last
    units_history_12m: Optional[dict[str, float]] = None  # "Dec-2025": 180
    previous_year_same_month_units: Optional[float] = None

    # --- meter snapshot (CSM 6.1.3)
    meter_snapshot_present: Optional[bool] = None
    meter_snapshot_legible: Optional[bool] = None
    meter_snapshot_reading: Optional[float] = None
    meter_snapshot_date: Optional[date] = None
    meter_number_on_snapshot: Optional[str] = None

    # --- how the bill was produced
    billing_type: Optional[Literal["actual", "estimated", "defective_average"]] = None
    billing_type_raw: Optional[str] = None
    consecutive_estimated_bills: Optional[int] = None

    # --- the consumer's own evidence (optional upload of their own meter photo)
    user_meter_reading: Optional[float] = None
    user_meter_reading_date: Optional[date] = None

    # --- money, exactly as printed
    energy_charges: Optional[float] = None
    energy_rate_printed: Optional[float] = None       # Rs/unit, if printed
    fixed_charges: Optional[float] = None
    fca_per_unit_printed: Optional[float] = None
    qta_per_unit_printed: Optional[float] = None
    fc_surcharge_per_unit_printed: Optional[float] = None
    adjustments_total: Optional[float] = None
    electricity_duty: Optional[float] = None
    gst: Optional[float] = None
    ptv_fee: Optional[float] = None
    taxes_total: Optional[float] = None
    arrears: Optional[float] = None
    installments: Optional[float] = None
    late_payment_surcharge: Optional[float] = None
    total_payable: Optional[float] = None
    payable_within_due_date: Optional[float] = None

    @field_validator("reference_number", mode="before")
    @classmethod
    def _digits_only(cls, v: Any) -> Any:
        """Keep the digits, and keep a trailing U or R — on a LESCO bill that letter
        is not noise, it says whether the connection is urban or rural."""
        if isinstance(v, str):
            if "*" in v:          # already masked — never destroy a masked value
                return v
            text = v.strip().upper()
            digits = "".join(ch for ch in text if ch.isdigit())
            if not digits:
                return text or None
            suffix = "U" if text.endswith("U") else ("R" if text.endswith("R") else "")
            return digits + suffix
        return v

    @field_validator("consumer_id", mode="before")
    @classmethod
    def _consumer_id_digits(cls, v: Any) -> Any:
        if isinstance(v, str):
            digits = "".join(ch for ch in v if ch.isdigit())
            return digits or None
        return v

    @field_validator("meter_number", "meter_number_on_snapshot", mode="before")
    @classmethod
    def _clean_meter(cls, v: Any) -> Any:
        """Meter numbers may be alphanumeric (LES-3481907); keep what is printed."""
        if isinstance(v, str):
            cleaned = "".join(ch for ch in v.upper() if ch.isalnum())
            return cleaned or None
        return v


class FieldConfidence(BaseModel):
    """Per-field extraction confidence, 0.0–1.0, straight from the reader."""

    model_config = ConfigDict(extra="allow")
    values: dict[str, float] = Field(default_factory=dict)

    def get(self, field: str, default: float = 1.0) -> float:
        return float(self.values.get(field, default))


class ExtractionResult(BaseModel):
    """Output of the reader (Claude / OCR / PDF text / manual form)."""

    model_config = ConfigDict(extra="forbid")

    fields: BillData
    confidence: FieldConfidence = Field(default_factory=FieldConfidence)
    source: Literal["claude", "ocr_image", "pdf_text", "manual", "sample"] = "manual"
    source_detail: str = ""
    model_id: Optional[str] = None
    warnings: list[str] = Field(default_factory=list)
    unreadable_fields: list[str] = Field(default_factory=list)
    needs_confirmation: list[str] = Field(default_factory=list)
    raw_text_preview: Optional[str] = None


# --------------------------------------------------------------------------
# 2. what the rules produce
# --------------------------------------------------------------------------
class Evidence(BaseModel):
    label: str
    value: str
    source: str = "bill"          # bill | calculation | tariff | user


class RuleCitation(BaseModel):
    clause: str                   # "CSM 6.1.3"
    source: str                   # "NEPRA Consumer Service Manual (rev. 26.11.2025)"
    text: str                     # the rule, in words


class CheckResult(BaseModel):
    id: str
    title: str
    title_ur: str
    status: CheckStatus
    rule: RuleCitation
    summary: str                  # plain-language, one line
    summary_ur: str
    evidence: list[Evidence] = Field(default_factory=list)
    overcharge_pkr: float = 0.0
    overcharge_basis: str = ""
    remedy: str = ""
    remedy_ur: str = ""
    confidence: Confidence = "high"
    contributes_to_claim: bool = False


class MoneyLine(BaseModel):
    label: str
    amount: float
    note: str = ""


class BillBreakdown(BaseModel):
    """An auditable, line-by-line reconstruction of one month's bill."""

    label: str
    units: float
    category: str
    lines: list[MoneyLine]
    total: float
    notes: list[str] = Field(default_factory=list)


class Overcharge(BaseModel):
    currency: str = "PKR"
    total_pkr: float = 0.0
    is_estimate: bool = True
    confidence: Confidence = "medium"
    basis: str = ""
    steps: list[MoneyLine] = Field(default_factory=list)
    printed_total: Optional[float] = None
    corrected_total: Optional[float] = None
    corrected_breakdown: Optional[BillBreakdown] = None
    disclaimer: str = (
        "Estimated from the tariff configuration named above, preferring the rates, "
        "adjustments and taxes printed on your own bill wherever they are legible. "
        "Your distribution company's final working may differ; this figure is the "
        "basis of a claim, not a demand."
    )


class BillSummary(BaseModel):
    utility: str = "LESCO"
    reference_masked: Optional[str] = None
    billing_month: Optional[str] = None
    units_billed: Optional[float] = None
    category_applied: Optional[str] = None
    billing_days: Optional[int] = None
    current_charges: Optional[float] = None


class PrivacyNote(BaseModel):
    processed_in_memory: bool = True
    stored: bool = False
    masked: list[str] = Field(default_factory=list)
    sign_up_required: bool = False
    cnic_required: bool = False


class TariffInfo(BaseModel):
    id: str
    label: str
    notification: str
    effective_from: str
    verified_on: str
    legal_max_billing_days: int


class AuditReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report_id: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    engine_version: str
    tariff: TariffInfo
    bill: BillSummary

    verdict: Verdict
    provisional: bool = False
    headline: str = ""
    headline_ur: str = ""

    checks: list[CheckResult]
    violations: int = 0
    warnings: int = 0
    passed: int = 0
    needs_data: int = 0

    overcharge: Overcharge
    needs_confirmation: list[str] = Field(default_factory=list)
    data_gaps: list[str] = Field(default_factory=list)

    privacy: PrivacyNote = Field(default_factory=PrivacyNote)
    disclaimer: str = (
        "BillSahi reports a possible violation of a named rule and shows the evidence. "
        "It does not allege fraud, it is not legal advice, and filing a complaint is "
        "always your own decision."
    )
    sources: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------
# 3. API request/response envelopes
# --------------------------------------------------------------------------
class AuditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fields: BillData
    confidence: Optional[FieldConfidence] = None
    confirmed: list[str] = Field(default_factory=list)


class ComplaintRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fields: BillData
    include_personal_details: bool = True
    addressee: Literal["lesco", "nepra", "both"] = "both"
    complainant_name: Optional[str] = None
    complainant_contact: Optional[str] = None
    complainant_address: Optional[str] = None


class ComplaintDocument(BaseModel):
    lang: Literal["en", "ur"]
    title: str
    addressee: str
    body: str


class ComplaintResponse(BaseModel):
    complaints: list[ComplaintDocument]
    overcharge_pkr: float
    violations_cited: list[str]
    privacy_note: str
    not_legal_advice: str


class SampleBill(BaseModel):
    id: str
    title: str
    title_ur: str
    story: str
    expected: str
    fields: BillData
    filename: str


class HealthResponse(BaseModel):
    status: str
    engine_version: str
    tariff_config: str
    claude_enabled: bool
    ocr_enabled: bool
    mode: str
    tariff_stale: bool = False
    tariff_stale_note: str = ""
