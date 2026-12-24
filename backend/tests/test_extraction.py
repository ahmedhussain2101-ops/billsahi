"""Reader tests — the no-AI path, proved on real documents.

These run the whole pipeline the demo uses: a generated LESCO-style PDF goes in,
the text-layer parser reads it, and the audit comes out.  No mocks, no shortcuts.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.config import STATIC_DIR  # noqa: E402
from app.data.samples import SAMPLES, get_sample  # noqa: E402
from app.extract.parser import parse_bill_text  # noqa: E402
from app.extract.service import extract_from_upload, extraction_capabilities  # noqa: E402
from app.rules.engine import audit  # noqa: E402
from app.schemas import Category, CheckStatus  # noqa: E402

SAMPLE_DIR = STATIC_DIR / "samples"


def sample_path(sample) -> pathlib.Path:
    return SAMPLE_DIR / sample.filename


# ---------------------------------------------------------------- capabilities
def test_manual_entry_is_always_available():
    caps = extraction_capabilities()
    assert caps["manual_entry_enabled"] is True
    assert caps["pdf_text_enabled"] is True
    assert isinstance(caps["mode"], str) and caps["mode"]


def test_extraction_degrades_to_manual_on_garbage():
    result = extract_from_upload("nothing.txt", b"\x00\x01\x02 not a bill at all", try_claude=False)
    assert result.source == "manual"
    assert result.fields.units_billed is None
    assert result.warnings


# ---------------------------------------------------------------- parser unit tests
def test_parser_reads_a_minimal_lesco_bill():
    text = """
    LAHORE ELECTRIC SUPPLY COMPANY (LESCO)
    CONSUMER NAME MUHAMMAD ILYAS
    ADDRESS HOUSE 14, STREET 6, ICHHRA, LAHORE
    REFERENCE NO 041234567930793
    METER NO LES-3481907
    TARIFF A-1a(01) (Residential)
    SANCTIONED LOAD 2.00 KW single phase
    CATEGORY UN-PROTECTED
    BILLING MONTH DEC-2026
    PREVIOUS READING 18420
    PRESENT READING 18632
    UNITS CONSUMED 212
    PREVIOUS READING DATE 12-NOV-2026
    READING DATE 16-DEC-2026
    READING TYPE ACTUAL
    TOTAL PAYABLE WITHIN DUE DATE Rs 10,989.20
    """
    bill, confidence, warnings = parse_bill_text(text)
    assert bill.reference_number == "041234567930793"
    assert bill.units_billed == 212
    assert bill.meter_reading_current == 18632
    assert bill.meter_reading_previous == 18420
    assert str(bill.reading_date_previous) == "2026-11-12"
    assert str(bill.reading_date_current) == "2026-12-16"
    assert bill.category_applied == Category.UNPROTECTED
    assert bill.total_payable == 10989.20
    assert bill.sanctioned_load_kw == 2.0
    assert confidence.values["units_billed"] >= 0.9
    assert not warnings


def test_parser_does_not_mistake_the_previous_reading_date_for_the_current_one():
    text = "PREVIOUS READING DATE 12-NOV-2026\nREADING DATE 16-DEC-2026"
    bill, _, _ = parse_bill_text(text)
    assert str(bill.reading_date_previous) == "2026-11-12"
    assert str(bill.reading_date_current) == "2026-12-16"


def test_parser_detects_a_missing_snapshot():
    bill, _, _ = parse_bill_text("METER SNAPSHOT\n(no snapshot printed)\nUNITS CONSUMED 150")
    assert bill.meter_snapshot_present is False


def test_parser_reads_estimated_billing_and_the_count():
    bill, _, _ = parse_bill_text("READING TYPE ESTIMATED — METER DEFECTIVE\nESTIMATED BILLS IN A ROW5")
    assert bill.billing_type == "estimated" or bill.billing_type == "defective_average"
    assert bill.consecutive_estimated_bills == 5


def test_parser_handles_urdu_digits():
    bill, _, _ = parse_bill_text("UNITS CONSUMED ۲۱۲\nPRESENT READING ۱۸۶۳۲")
    assert bill.units_billed == 212
    assert bill.meter_reading_current == 18632


def test_parser_warns_when_nothing_is_recognised():
    _, _, warnings = parse_bill_text("hello world this is a shopping list")
    assert warnings and "No familiar LESCO bill labels" in warnings[0]


# ---------------------------------------------------------------- whole pipeline
@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s.id)
def test_every_sample_pdf_is_readable_end_to_end(sample):
    path = sample_path(sample)
    if not path.exists():
        pytest.skip("run scripts/make_sample_bills.py first")
    result = extract_from_upload(path.name, path.read_bytes(), try_claude=False)
    assert result.source == "pdf_text"
    fields = result.fields
    assert fields.units_billed == sample.fields.units_billed
    assert fields.total_payable == pytest.approx(sample.fields.total_payable, abs=0.5)
    assert fields.category_applied == sample.fields.category_applied
    assert fields.reading_date_current == sample.fields.reading_date_current
    report = audit(fields)
    assert report.verdict is not None
    assert len(report.checks) == 8


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s.id)
def test_reading_the_pdf_reproduces_the_direct_audit_where_the_bill_holds_the_evidence(sample):
    """The pipeline from a real document must reach the same verdicts."""
    path = sample_path(sample)
    if not path.exists():
        pytest.skip("run scripts/make_sample_bills.py first")
    direct = audit(sample.fields)
    from_pdf = audit(extract_from_upload(path.name, path.read_bytes(), try_claude=False).fields)
    assert from_pdf.verdict == direct.verdict
    direct_fails = {c.id for c in direct.checks if c.status == CheckStatus.FAIL}
    pdf_fails = {c.id for c in from_pdf.checks if c.status == CheckStatus.FAIL}
    assert pdf_fails <= direct_fails | {"average_billing"}, (sample.id, direct_fails, pdf_fails)


def test_consumer_evidence_that_is_not_printed_on_the_bill_changes_the_claim():
    """Adding the household's own meter reading increases the claim, as it should."""
    sample = get_sample("average-billing-no-snapshot")
    path = sample_path(sample)
    if not path.exists():
        pytest.skip("run scripts/make_sample_bills.py first")
    without = audit(extract_from_upload(path.name, path.read_bytes(), try_claude=False).fields)
    with_evidence = audit(sample.fields)
    assert with_evidence.overcharge.total_pkr > without.overcharge.total_pkr
    assert any(c.id == "advance_reading" and c.status == CheckStatus.FAIL
               for c in with_evidence.checks)


def test_low_confidence_fields_are_listed_for_confirmation():
    sample = get_sample("clean-protected")
    path = sample_path(sample)
    if not path.exists():
        pytest.skip("run scripts/make_sample_bills.py first")
    result = extract_from_upload(path.name, path.read_bytes(), try_claude=False)
    assert isinstance(result.needs_confirmation, list)
    for field in result.needs_confirmation:
        assert result.confidence.values[field] < 0.75
