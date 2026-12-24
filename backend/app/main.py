"""BillSahi — HTTP API.

Privacy is enforced here, not promised in a paragraph:
  * uploads are read into memory and dropped when the response is sent;
  * no endpoint writes a bill, a name, an address or a reference number to disk;
  * responses carry `Cache-Control: no-store`;
  * request bodies are never logged.
"""

from __future__ import annotations

import io
import json
import logging
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .complaint.generator import build_complaints
from .data.samples import SAMPLES, get_sample
from .extract.service import extract_from_upload, extraction_capabilities
from .history import merge_history
from .privacy import masking
from . import reference as ref_mod
from .rules.engine import ENGINE_VERSION, audit
from .schemas import (
    AuditRequest,
    BillData,
    ComplaintRequest,
    ExtractionResult,
    HealthResponse,
    SampleBill,
    FieldConfidence,
)
from .tariff.loader import available_tariffs, load_tariff

# keep request bodies out of the logs
logging.getLogger("uvicorn.access").setLevel(logging.WARNING)

def tariff_is_stale(tariff) -> bool:
    """True when the tariff configuration in use is past its notified period.

    NEPRA notifies new schedules and quarterly adjustments. A stale config does not
    make the rule findings wrong, but it does make the rupee figures unreliable —
    so it is said plainly rather than buried."""
    from datetime import date as _date
    try:
        end = _date.fromisoformat(str(tariff["effective_to"]))
    except Exception:
        return False
    return _date.today() > end


def tariff_staleness_note(tariff) -> str:
    if not tariff_is_stale(tariff):
        return ""
    return (
        f"The tariff configuration in use ({tariff.id}) covers {tariff['effective_from']} to "
        f"{tariff['effective_to']}, which has passed. The rule findings are unaffected, but the rupee "
        f"figures may be out of date. Update backend/app/tariff/ from the current NEPRA notification."
    )


app = FastAPI(
    title="BillSahi",
    version=ENGINE_VERSION,
    description="Is your electricity bill legal? BillSahi checks a LESCO bill against NEPRA's own rules, "
                "shows the evidence, works out the rupees, and drafts the complaint in Urdu and English.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOW_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def no_store(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


# --------------------------------------------------------------------------
@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    caps = extraction_capabilities()
    tariff = load_tariff()
    return HealthResponse(
        status="ok",
        engine_version=ENGINE_VERSION,
        tariff_config=f"{tariff.id} ({tariff['effective_from']} → {tariff['effective_to']})",
        claude_enabled=caps["claude_enabled"],
        ocr_enabled=caps["ocr_enabled"],
        mode=caps["mode"],
        tariff_stale=tariff_is_stale(tariff),
        tariff_stale_note=tariff_staleness_note(tariff),
    )


@app.post("/api/history")
async def history(
    current: str = Form(...),
    earlier: list[UploadFile] = File(default=[]),
) -> dict:
    """Reads earlier bills and folds their usage history into the current one.

    Strengthens two rules that a single bill cannot prove on its own: consecutive
    estimated billing (CSM 4.3.1) and the year-on-year spike check. The bills are
    read in memory and dropped when this response is sent.
    """
    try:
        current_bill = BillData(**json.loads(current))
    except Exception:
        raise HTTPException(status_code=400, detail="The current bill's fields could not be read.")

    earlier_bills: list[BillData] = []
    read_notes: list[dict] = []
    for upload in earlier[:4]:
        content = await upload.read()
        if not content:
            continue
        if len(content) > config.MAX_UPLOAD_BYTES:
            read_notes.append({"file": upload.filename, "read": False,
                               "reason": "larger than 12 MB, so it was skipped"})
            continue
        result = extract_from_upload(upload.filename or "earlier-bill", content)
        earlier_bills.append(result.fields)
        read_notes.append({
            "file": upload.filename,
            "read": result.fields.units_billed is not None,
            "billing_month": result.fields.billing_month,
            "units": result.fields.units_billed,
            "billing_type": result.fields.billing_type,
            "reason": "; ".join(result.warnings[:1]) if result.warnings else "",
        })
        del content

    merged, summary = merge_history(current_bill, earlier_bills)
    return {"fields": merged.model_dump(mode="json"), "history": summary, "files": read_notes}


@app.post("/api/reference")
def reference_decode(payload: dict) -> dict:
    """Everything that can honestly be said about a LESCO reference number."""
    return ref_mod.decode_reference(payload.get("reference_number"))


@app.get("/api/duplicate-bill-link")
def duplicate_bill_link() -> dict:
    """LESCO's official duplicate-bill portal, for households holding only a reference number."""
    return {
        "url": ref_mod.DUPLICATE_BILL_URL,
        "label": ref_mod.DUPLICATE_BILL_LABEL,
        "note": "Official PITC portal operated for LESCO. Open it, enter your 14-digit reference number, "
                "download the PDF, then bring it back here — BillSahi reads that PDF directly.",
        "note_ur": "یہ لیسکو کا سرکاری پورٹل ہے۔ اسے کھولیں، اپنا 14 ہندسوں کا ریفرنس نمبر درج کریں، پی ڈی ایف "
                   "ڈاؤن لوڈ کریں، پھر یہاں واپس لائیں — بل ساہی وہ پی ڈی ایف براہِ راست پڑھ لیتا ہے۔",
    }


@app.get("/api/about")
def about() -> dict:
    """Everything a judge, a regulator or a sceptic needs to check our work."""
    tariff = load_tariff()
    caps = extraction_capabilities()
    return {
        "name": "BillSahi",
        "tagline": "Is your electricity bill legal? Now you can check.",
        "engine_version": ENGINE_VERSION,
        "principle": "AI reads the bill. Rules make the decision.",
        "checks": [
            {"id": "billing_period", "rule": "Notified tariff terms — a billing month of 30 days or less"},
            {"id": "slab_jump", "rule": "Tariff terms — slab application over a lawful billing month"},
            {"id": "protected_lifeline_status", "rule": "Annex A-1 — protected / lifeline classification"},
            {"id": "meter_snapshot", "rule": "CSM 6.1.3 — legible meter snapshot on the bill"},
            {"id": "average_billing", "rule": "CSM 4.3.1 — two months of average billing at most"},
            {"id": "advance_reading", "rule": "CSM 6.1.1 / 6.4.1 — no charging beyond the meter"},
            {"id": "unusual_spike", "rule": "BillSahi heuristic — warning only, never a claim"},
            {"id": "bill_arithmetic", "rule": "CSM 6.4.1 — units must equal the difference between the readings"},
        ],
        "tariff": {
            "id": tariff.id,
            "label": tariff.label,
            "effective_from": tariff["effective_from"],
            "effective_to": tariff["effective_to"],
            "verified_on": tariff["verified_on"],
            "notification": tariff.notification_summary,
            "categories": tariff.categories,
            "adjustments": tariff["adjustments"],
            "taxes": tariff["taxes"],
            "billing_period": tariff["billing_period"],
            "verification": tariff["verification"],
            "available_configs": available_tariffs(),
        },
        "readers": caps,
        "privacy": {
            "stored": False,
            "processed_in_memory": True,
            "masked_fields": ["name", "address", "reference number", "meter number"],
            "sign_up_required": False,
            "cnic_required": False,
            "analytics": False,
        },
        "limits": [
            "BillSahi reports a possible violation of a named rule. It never alleges fraud.",
            "It is not legal advice. Filing a complaint is always the household's decision.",
            "Rupee figures are estimates, computed from the dated tariff configuration and from what is printed "
            "on the bill itself.",
        ],
        "sources": tariff.sources,
        "tariff_stale": tariff_is_stale(tariff),
        "tariff_stale_note": tariff_staleness_note(tariff),
        "duplicate_bill": {"url": ref_mod.DUPLICATE_BILL_URL, "label": ref_mod.DUPLICATE_BILL_LABEL},
    }


# --------------------------------------------------------------------------
@app.post("/api/extract", response_model=ExtractionResult)
async def extract(file: UploadFile = File(...)) -> ExtractionResult:
    """Read a bill photo or PDF. The upload is held in memory and then dropped."""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file was empty.")
    if len(content) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="That file is larger than 12 MB. Photograph the bill again, "
                                                    "or upload a smaller copy.")
    filename = file.filename or "bill"
    try:
        result = extract_from_upload(filename, content)
    finally:
        del content  # processed in memory, never stored
    return result


@app.post("/api/extract/meter")
async def extract_meter(file: UploadFile = File(...)) -> dict:
    """Optional: read the household's own meter photograph."""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file was empty.")
    if len(content) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="That image is larger than 12 MB.")
    caps = extraction_capabilities()
    if caps["claude_enabled"]:
        from .extract import claude
        try:
            reading = claude.read_meter_photo(file.filename or "meter.jpg", content)
            return {"ok": True, "source": "claude", **reading}
        except Exception as exc:
            return {"ok": False, "source": "claude", "error": type(exc).__name__,
                    "note": "Type the number you can see on the meter instead."}
    if caps["ocr_enabled"]:
        from .extract.ocr import ocr_image_to_text
        try:
            text, score = ocr_image_to_text(content)
            import re
            digits = re.findall(r"\d{3,6}(?:\.\d)?", text or "")
            return {"ok": bool(digits), "source": "ocr_image",
                    "meter_reading": float(digits[0]) if digits else None,
                    "legible": bool(digits), "confidence": round(score, 2),
                    "note": "Check this number against your meter before relying on it."}
        except Exception as exc:
            return {"ok": False, "source": "ocr_image", "error": type(exc).__name__}
    return {"ok": False, "source": "manual",
            "note": "Automatic meter reading is not available here — type the number shown on your meter."}


# --------------------------------------------------------------------------
@app.post("/api/audit")
def run_audit(request: AuditRequest) -> dict:
    """The rules run here. Deterministic, offline, and identical every time."""
    report = audit(request.fields, confidence=request.confidence, confirmed=request.confirmed)
    return report.model_dump(mode="json")


@app.post("/api/audit/masked")
def run_audit_masked(request: AuditRequest) -> dict:
    """Same audit, with every identifying field masked — safe to screenshot or share."""
    masked = masking.mask_bill(request.fields)
    report = audit(masked, confidence=request.confidence, confirmed=request.confirmed)
    return report.model_dump(mode="json")


@app.post("/api/complaint")
def complaint(request: ComplaintRequest) -> dict:
    report = audit(request.fields)
    response = build_complaints(
        request.fields,
        report,
        include_personal_details=request.include_personal_details,
        addressee=request.addressee,
        complainant_name=request.complainant_name,
        complainant_contact=request.complainant_contact,
        complainant_address=request.complainant_address,
    )
    return {"report": report.model_dump(mode="json"), "complaint": response.model_dump(mode="json")}


@app.post("/api/complaint/text")
def complaint_text(request: ComplaintRequest) -> PlainTextResponse:
    """The complaint as a plain .txt download."""
    report = audit(request.fields)
    response = build_complaints(
        request.fields, report,
        include_personal_details=request.include_personal_details,
        addressee=request.addressee,
        complainant_name=request.complainant_name,
        complainant_contact=request.complainant_contact,
        complainant_address=request.complainant_address,
    )
    body = "\n\n" + ("=" * 78) + "\n\n".join(
        f"{c.title}\n{'-' * 78}\n\n{c.body}" for c in response.complaints
    )
    return PlainTextResponse(
        body,
        headers={"Content-Disposition": 'attachment; filename="billsahi-complaint.txt"'},
    )


# --------------------------------------------------------------------------
@app.get("/api/samples", response_model=list[SampleBill])
def samples() -> list[SampleBill]:
    return SAMPLES


@app.get("/api/samples/{sample_id}")
def sample(sample_id: str) -> dict:
    s = get_sample(sample_id)
    if not s:
        raise HTTPException(status_code=404, detail="No such sample bill.")
    report = audit(s.fields)
    return {"sample": s.model_dump(mode="json"), "report": report.model_dump(mode="json")}


@app.get("/api/samples/{sample_id}/pdf")
def sample_pdf(sample_id: str):
    """The sample as a printable LESCO-style PDF — useful for testing the reader."""
    s = get_sample(sample_id)
    if not s:
        raise HTTPException(status_code=404, detail="No such sample bill.")
    path = config.STATIC_DIR / "samples" / s.filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Sample PDF has not been generated yet. "
                                                    "Run: python scripts/make_sample_bills.py")
    return FileResponse(path, media_type="application/pdf", filename=s.filename)


@app.get("/api/samples/{sample_id}/audit")
def sample_audit(sample_id: str) -> dict:
    return sample(sample_id)["report"]


# --------------------------------------------------------------------------
@app.get("/api/nepra-cases")
def nepra_cases() -> dict:
    """The regression cases and the current agreement rate with NEPRA's findings."""
    from .data.nepra_cases import NEPRA_CASES
    from .schemas import CheckStatus

    rows, agreed = [], 0
    for case in NEPRA_CASES:
        report = audit(case.bill)
        flagged = {c.id for c in report.checks if c.status == CheckStatus.FAIL}
        if case.expect_no_violation:
            ok = not flagged
        else:
            ok = set(case.expected_violations).issubset(flagged)
        agreed += 1 if ok else 0
        rows.append({
            "case_id": case.case_id,
            "title": case.title,
            "nepra_finding": case.nepra_finding,
            "source": case.source,
            "expected": case.expected_violations,
            "flagged": sorted(flagged),
            "agreed": ok,
            "overcharge_pkr": report.overcharge.total_pkr,
        })
    return {
        "cases": rows,
        "agreed": agreed,
        "total": len(NEPRA_CASES),
        "agreement_rate": round(100.0 * agreed / len(NEPRA_CASES), 1) if NEPRA_CASES else 0.0,
        "note": "These cases are reconstructed from NEPRA's published findings (see backend/app/data/nepra_cases.py). "
                "Loading the actual published decisions against LESCO, as the proposal commits to on 23 December, "
                "replaces this set and produces the number we report.",
    }


# --------------------------------------------------------------------------
# frontend
# --------------------------------------------------------------------------
if config.STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def index():
    index_file = config.FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return JSONResponse({"app": "BillSahi", "docs": "/docs"})


@app.get("/app.js", include_in_schema=False)
def app_js():
    return FileResponse(config.FRONTEND_DIR / "app.js", media_type="application/javascript")


@app.get("/styles.css", include_in_schema=False)
def styles_css():
    return FileResponse(config.FRONTEND_DIR / "styles.css", media_type="text/css")
