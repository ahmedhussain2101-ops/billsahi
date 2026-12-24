"""API tests — the surface the browser actually talks to."""

from __future__ import annotations

import pathlib
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.main import app  # noqa: E402

client = TestClient(app)


def sample_payload(sample_id="late-reading-slab-jump"):
    samples = client.get("/api/samples").json()
    s = next(x for x in samples if x["id"] == sample_id)
    return {"fields": s["fields"]}


def test_health_reports_the_mode_it_is_running_in():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["engine_version"]
    assert isinstance(body["claude_enabled"], bool)
    assert "manual" in body["mode"].lower() or "ocr" in body["mode"].lower() or "claude" in body["mode"].lower()


def test_about_publishes_the_rules_and_the_sources():
    body = client.get("/api/about").json()
    assert body["principle"] == "AI reads the bill. Rules make the decision."
    assert len(body["checks"]) == 8
    assert body["tariff"]["billing_period"]["legal_max_days"] == 30
    assert body["privacy"]["stored"] is False
    assert body["sources"]


def test_audit_endpoint_returns_a_full_report():
    r = client.post("/api/audit", json=sample_payload())
    assert r.status_code == 200
    body = r.json()
    assert body["verdict"] == "violation_found"
    assert len(body["checks"]) == 8
    assert body["overcharge"]["total_pkr"] > 0
    assert body["tariff"]["legal_max_billing_days"] == 30


def test_audit_is_deterministic_over_http():
    payload = sample_payload("status-downgrade")
    a = client.post("/api/audit", json=payload).json()
    b = client.post("/api/audit", json=payload).json()
    assert a["overcharge"]["total_pkr"] == b["overcharge"]["total_pkr"]


def test_audit_with_no_fields_asks_for_more_data():
    r = client.post("/api/audit", json={"fields": {}})
    assert r.status_code == 200
    assert r.json()["verdict"] == "needs_more_data"


def test_masked_audit_hides_identity():
    r = client.post("/api/audit/masked", json=sample_payload("late-reading-slab-jump"))
    assert r.status_code == 200
    text = r.text
    assert "Muhammad Ilyas" not in text
    assert "041234567930793" not in text
    assert "4700" in text  # the masked tail of the 14-digit reference is still shown


def test_complaint_endpoint_returns_urdu_and_english():
    r = client.post("/api/complaint", json={"fields": sample_payload()["fields"], "include_personal_details": True})
    assert r.status_code == 200
    complaints = r.json()["complaint"]["complaints"]
    assert {c["lang"] for c in complaints} == {"en", "ur"}
    assert any("شکایت" in c["body"] for c in complaints)
    assert "not stored" in r.json()["complaint"]["privacy_note"].lower()


def test_complaint_text_download_is_plain_text():
    r = client.post("/api/complaint/text", json={"fields": sample_payload()["fields"]})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    assert "attachment" in r.headers.get("content-disposition", "")
    assert "BillSahi" in r.text


def test_samples_are_listed_and_auditable():
    samples = client.get("/api/samples").json()
    assert len(samples) >= 4
    body = client.get("/api/samples/late-reading-slab-jump").json()
    assert body["report"]["verdict"] == "violation_found"


def test_sample_pdfs_are_served():
    r = client.get("/api/samples/late-reading-slab-jump/pdf")
    assert r.status_code == 200
    assert r.content[:5] == b"%PDF-"


def test_nepra_case_endpoint_reports_the_agreement_rate():
    body = client.get("/api/nepra-cases").json()
    assert body["total"] >= 10
    assert body["agreed"] == body["total"]
    assert body["agreement_rate"] == 100.0
    assert "reconstructed" in body["note"].lower() or "reconstruct" in body["note"].lower()


def test_upload_reads_a_real_sample_pdf():
    pdf = client.get("/api/samples/status-downgrade/pdf").content
    r = client.post("/api/extract", files={"file": ("bill.pdf", pdf, "application/pdf")})
    assert r.status_code == 200
    body = r.json()
    assert body["source"] in ("pdf_text", "claude")
    assert body["fields"]["units_billed"] == 212


def test_upload_rejects_an_empty_file():
    r = client.post("/api/extract", files={"file": ("empty.pdf", b"", "application/pdf")})
    assert r.status_code == 400


def test_upload_of_rubbish_falls_back_to_manual_entry_rather_than_erroring():
    r = client.post("/api/extract", files={"file": ("x.bin", b"\x00\x01garbage", "application/octet-stream")})
    assert r.status_code == 200
    assert r.json()["source"] == "manual"


def test_responses_are_never_cached():
    r = client.get("/api/health")
    assert r.headers.get("cache-control") == "no-store"


def test_reference_decode_endpoint_validates_and_classifies():
    r = client.post("/api/reference", json={"reference_number": "10112510994700 U"})
    assert r.status_code == 200
    body = r.json()
    assert body["valid_format"] is True
    assert body["connection_class"] == "urban"
    assert body["printed_groups"] == "10 11251 0994700"
    assert body["internal_breakdown"]["verified"] is False


def test_reference_decode_flags_a_misread_number():
    body = client.post("/api/reference", json={"reference_number": "0412345679307"}).json()
    assert body["valid_format"] is False
    assert "14" in body["format_note"]


def test_duplicate_bill_link_is_the_official_portal():
    body = client.get("/api/duplicate-bill-link").json()
    assert body["url"] == "https://bill.pitc.com.pk/lescobill"
    assert "official" in body["note"].lower()


def test_history_endpoint_folds_earlier_bills_in():
    import json as _json
    samples = client.get("/api/samples").json()
    current = next(s for s in samples if s["id"] == "average-billing-no-snapshot")["fields"]
    files = [
        ("earlier1.pdf", client.get("/api/samples/clean-protected/pdf").content, "application/pdf"),
        ("earlier2.pdf", client.get("/api/samples/status-downgrade/pdf").content, "application/pdf"),
    ]
    r = client.post("/api/history", data={"current": _json.dumps(current)}, files=[
        ("earlier", f) for f in files
    ])
    assert r.status_code == 200
    body = r.json()
    assert body["history"]["bills_read"] == 2
    assert "not stored" in body["history"]["privacy"].lower()


def test_health_reports_whether_the_tariff_config_has_expired():
    body = client.get("/api/health").json()
    assert "tariff_stale" in body
    assert isinstance(body["tariff_stale"], bool)


def test_the_app_serves_the_interface():
    r = client.get("/")
    assert r.status_code == 200
    assert "BillSahi" in r.text


def test_frontend_assets_are_served():
    assert client.get("/app.js").status_code == 200
    assert client.get("/styles.css").status_code == 200


def test_interface_exposes_duplicate_history_and_reference_tools():
    html = client.get("/").text
    js = client.get("/app.js").text
    assert "https://bill.pitc.com.pk/lescobill" in html
    for element_id in ("duplicateBillLink", "earlierBills", "readHistory", "checkReference"):
        assert f'id="{element_id}"' in html
    assert "/api/history" in js
    assert "/api/reference" in js


def test_api_never_returns_a_stack_trace():
    r = client.post("/api/audit", json={"fields": {"units_billed": "not a number"}})
    assert r.status_code in (200, 422)
    assert "Traceback" not in r.text
