"""Privacy tests.

These are not decoration.  The proposal promises that a bill is never stored and
that name, address and reference number are masked.  These tests fail the build
if that ever stops being true.
"""

from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.data.samples import SAMPLES, get_sample  # noqa: E402
from app.privacy import masking  # noqa: E402
from app.rules.engine import audit  # noqa: E402


def test_reference_number_keeps_only_the_last_four_digits():
    masked = masking.mask_reference("041234567930793")
    assert masked == "****-****-0793"
    assert "0412345679" not in masked


def test_name_is_masked_but_keeps_the_first_given_name():
    masked = masking.mask_name("Muhammad Ilyas")
    assert masked.startswith("Muhammad ")
    assert "Ilyas" not in masked


def test_address_drops_house_and_street_numbers():
    masked = masking.mask_address("House 14, Street 6, Ichhra, Lahore")
    assert "14" not in masked and "6" not in masked
    assert "Lahore" in masked


def test_meter_number_is_masked():
    assert masking.mask_meter("LES-3481907").endswith("907")
    assert "3481907" not in masking.mask_meter("LES-3481907")


def test_no_personal_data_appears_in_an_audit_report():
    """The central privacy promise, asserted directly."""
    for sample in SAMPLES:
        bill = sample.fields
        raw_values = masking.personal_values(bill)
        assert raw_values, "sample should carry identifying data for this test to mean anything"
        blob = audit(bill).model_dump(mode="json")
        text = json.dumps(blob, ensure_ascii=False)
        for value in raw_values:
            assert value not in text, f"{value!r} leaked into the report for {sample.id}"


def test_masked_bill_removes_every_identifier():
    bill = get_sample("late-reading-slab-jump").fields
    masked = masking.mask_bill(bill)
    assert masked.consumer_name != bill.consumer_name
    assert masked.reference_number != bill.reference_number
    assert masked.address != bill.address
    assert masked.meter_number != bill.meter_number
    # but the audit still works on it
    assert audit(masked).verdict is not None


def test_masking_never_breaks_on_missing_values():
    assert masking.mask_name(None) is None
    assert masking.mask_reference(None) is None
    assert masking.mask_address(None) is None
    assert masking.mask_meter(None) is None
    assert masking.mask_name("   ") is None


def test_report_advertises_that_nothing_is_stored():
    report = audit(get_sample("clean-protected").fields)
    assert report.privacy.stored is False
    assert "reference number" in report.privacy.masked
