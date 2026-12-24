"""Rule and engine tests — the promises the product makes, written as assertions."""

from __future__ import annotations

import pathlib
import sys
from datetime import date

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.data.nepra_cases import NEPRA_CASES  # noqa: E402
from app.data.samples import SAMPLES, get_sample  # noqa: E402
from app.rules.engine import audit  # noqa: E402
from app.schemas import BillData, Category, CheckStatus, FieldConfidence, Verdict  # noqa: E402


def by_id(report, check_id):
    return next(c for c in report.checks if c.id == check_id)


# ---------------------------------------------------------------- the 7 + 1 checks
def test_eight_checks_always_run():
    report = audit(get_sample("clean-protected").fields)
    assert len(report.checks) == 8
    assert {c.id for c in report.checks} == {
        "billing_period", "slab_jump", "protected_lifeline_status", "meter_snapshot",
        "average_billing", "advance_reading", "unusual_spike", "bill_arithmetic",
    }


def test_every_check_cites_a_named_rule():
    report = audit(get_sample("late-reading-slab-jump").fields)
    for check in report.checks:
        assert check.rule.clause, check.id
        assert check.rule.source, check.id
        assert len(check.rule.text) > 40, check.id
        assert check.summary and check.summary_ur and check.title and check.title_ur


def test_billing_period_fails_above_thirty_days():
    report = audit(get_sample("late-reading-slab-jump").fields)
    check = by_id(report, "billing_period")
    assert check.status == CheckStatus.FAIL
    assert "34 days" in check.summary
    assert check.overcharge_pkr > 0


def test_billing_period_passes_at_thirty_days():
    bill = BillData(reading_date_previous=date(2026, 7, 12), reading_date_current=date(2026, 8, 11),
                    units_billed=150, category_applied=Category.PROTECTED)
    assert by_id(audit(bill), "billing_period").status == CheckStatus.PASS


def test_billing_period_needs_data_when_dates_are_missing():
    assert by_id(audit(BillData(units_billed=100)), "billing_period").status == CheckStatus.NEEDS_DATA


def test_slab_jump_flags_the_cliff():
    check = by_id(audit(get_sample("late-reading-slab-jump").fields), "slab_jump")
    assert check.status == CheckStatus.FAIL
    assert "200-unit" in check.summary


def test_slab_jump_passes_when_no_ceiling_was_crossed():
    assert by_id(audit(get_sample("average-billing-no-snapshot").fields), "slab_jump").status == CheckStatus.PASS


def test_protected_status_downgrade_is_caught():
    check = by_id(audit(get_sample("status-downgrade").fields), "protected_lifeline_status")
    assert check.status == CheckStatus.FAIL
    assert "Protected" in check.summary and "Un-protected" in check.summary


def test_a_correctly_billed_unprotected_household_is_not_accused():
    """A household that lawfully used 230 units must never be flagged."""
    bill = BillData(
        billing_month="Aug-2026", sanctioned_load_kw=1.0, connection_phase="single",
        reading_date_previous=date(2026, 7, 12), reading_date_current=date(2026, 8, 11),
        meter_reading_previous=5000, meter_reading_current=5230, units_billed=230,
        category_applied=Category.UNPROTECTED, category_applied_raw="UN-PROTECTED",
        units_history_last6=[180, 175, 190, 185, 178, 182], previous_year_same_month_units=176,
        meter_snapshot_present=True, meter_snapshot_legible=True, meter_snapshot_reading=5230,
        billing_type="actual", billing_type_raw="ACTUAL", total_payable=11500,
    )
    report = audit(bill)
    assert by_id(report, "protected_lifeline_status").status == CheckStatus.PASS
    assert report.verdict == Verdict.NO_VIOLATION_FOUND
    assert report.overcharge.total_pkr == 0


def test_missing_snapshot_is_flagged_under_csm_6_1_3():
    check = by_id(audit(get_sample("average-billing-no-snapshot").fields), "meter_snapshot")
    assert check.status == CheckStatus.FAIL
    assert "6.1.3" in check.rule.clause


def test_snapshot_reading_mismatch_is_flagged():
    bill = get_sample("clean-protected").fields.model_copy(update={"meter_snapshot_reading": 12100})
    assert by_id(audit(bill), "meter_snapshot").status == CheckStatus.FAIL


def test_endless_estimated_billing_is_flagged():
    check = by_id(audit(get_sample("average-billing-no-snapshot").fields), "average_billing")
    assert check.status == CheckStatus.FAIL
    assert "4.3.1" in check.rule.clause


def test_two_estimated_bills_is_only_a_warning():
    bill = get_sample("clean-protected").fields.model_copy(
        update={"billing_type": "estimated", "billing_type_raw": "ESTIMATED", "consecutive_estimated_bills": 2})
    assert by_id(audit(bill), "average_billing").status == CheckStatus.WARNING


def test_charging_beyond_the_meter_is_flagged():
    check = by_id(audit(get_sample("average-billing-no-snapshot").fields), "advance_reading")
    assert check.status == CheckStatus.FAIL
    assert check.overcharge_pkr > 0


def test_spike_is_only_ever_a_warning_never_a_claim():
    bill = get_sample("clean-protected").fields.model_copy(update={"previous_year_same_month_units": 50})
    check = by_id(audit(bill), "unusual_spike")
    assert check.status == CheckStatus.WARNING
    assert check.overcharge_pkr == 0
    assert check.contributes_to_claim is False


def test_bill_arithmetic_catches_units_the_readings_do_not_support():
    bill = get_sample("clean-protected").fields.model_copy(update={"units_billed": 190})
    check = by_id(audit(bill), "bill_arithmetic")
    assert check.status == CheckStatus.FAIL
    assert "45 units" in check.summary


# ---------------------------------------------------------------- verdicts
def test_clean_bill_says_so_plainly():
    report = audit(get_sample("clean-protected").fields)
    assert report.verdict == Verdict.NO_VIOLATION_FOUND
    assert report.overcharge.total_pkr == 0
    assert report.violations == 0


def test_empty_bill_asks_for_more_data_rather_than_guessing():
    report = audit(BillData())
    assert report.verdict == Verdict.NEEDS_MORE_DATA
    assert report.overcharge.total_pkr == 0


def test_violation_verdict_counts_are_consistent():
    report = audit(get_sample("late-reading-slab-jump").fields)
    assert report.verdict == Verdict.VIOLATION_FOUND
    assert report.violations == sum(1 for c in report.checks if c.status == CheckStatus.FAIL)
    assert report.violations + report.warnings + report.passed + report.needs_data == 8


# ---------------------------------------------------------------- the money promise
@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s.id)
def test_money_lines_add_up_to_the_total(sample):
    report = audit(sample.fields)
    total = round(sum(step.amount for step in report.overcharge.steps), 2)
    assert abs(total - report.overcharge.total_pkr) < 0.02, (sample.id, total, report.overcharge.total_pkr)


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s.id)
def test_overcharge_equals_printed_minus_corrected(sample):
    report = audit(sample.fields)
    over = report.overcharge
    if over.printed_total is not None and over.corrected_total is not None:
        assert abs(over.total_pkr - max(0.0, over.printed_total - over.corrected_total)) < 0.02


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s.id)
def test_no_individual_check_claims_more_than_the_total(sample):
    report = audit(sample.fields)
    for check in report.checks:
        assert check.overcharge_pkr <= report.overcharge.total_pkr + 0.01


def test_overcharge_is_never_negative():
    for sample in SAMPLES:
        assert audit(sample.fields).overcharge.total_pkr >= 0


def test_extra_days_and_slab_jump_are_separately_attributed():
    """The same rupees must never be counted under two heads."""
    report = audit(get_sample("late-reading-slab-jump").fields)
    period = by_id(report, "billing_period").overcharge_pkr
    slab = by_id(report, "slab_jump").overcharge_pkr
    status = by_id(report, "protected_lifeline_status").overcharge_pkr
    assert period > 0 and slab > 0 and status > 0
    assert abs((period + slab + status) - report.overcharge.total_pkr) < 0.02


def test_claim_never_exceeds_what_was_actually_charged():
    bill = get_sample("clean-protected").fields.model_copy(update={"total_payable": 100.0,
                                                                 "payable_within_due_date": 100.0})
    report = audit(bill)
    assert report.overcharge.total_pkr <= 100.0 + 0.01


# ---------------------------------------------------------------- confidence / honesty
def test_low_confidence_fields_are_surfaced_not_hidden():
    conf = FieldConfidence(values={"units_billed": 0.4, "reading_date_current": 0.9})
    report = audit(get_sample("clean-protected").fields, confidence=conf)
    assert "units billed" in report.needs_confirmation
    assert report.provisional is True


def test_confirming_a_field_clears_the_provisional_flag():
    conf = FieldConfidence(values={"units_billed": 0.4})
    report = audit(get_sample("clean-protected").fields, confidence=conf, confirmed=["units_billed"])
    assert report.needs_confirmation == []
    assert report.provisional is False


def test_report_never_says_fraud():
    for sample in SAMPLES:
        blob = audit(sample.fields).model_dump_json().lower()
        assert "fraud" not in blob.replace("does not allege fraud", "")


def test_report_carries_the_not_legal_advice_disclaimer():
    report = audit(get_sample("late-reading-slab-jump").fields)
    assert "not legal advice" in report.disclaimer.lower()


def test_report_states_that_nothing_is_stored():
    report = audit(get_sample("clean-protected").fields)
    assert report.privacy.stored is False
    assert report.privacy.processed_in_memory is True


def test_engine_is_deterministic():
    fields = get_sample("status-downgrade").fields
    a, b = audit(fields), audit(fields)
    assert a.overcharge.total_pkr == b.overcharge.total_pkr
    assert [c.model_dump() for c in a.checks] == [c.model_dump() for c in b.checks]


def test_twelve_month_history_is_used_to_derive_the_last_six():
    bill = BillData(
        billing_month="Dec-2026", units_billed=150, category_applied=Category.UNPROTECTED,
        units_history_12m={"Jun-2026": 150, "Jul-2026": 160, "Aug-2026": 145,
                           "Sep-2026": 155, "Oct-2026": 149, "Nov-2026": 152},
    )
    report = audit(bill)
    assert by_id(report, "protected_lifeline_status").status == CheckStatus.FAIL


# ---------------------------------------------------------------- NEPRA agreement
def test_billsahi_agrees_with_every_nepra_case():
    misses = []
    for case in NEPRA_CASES:
        report = audit(case.bill)
        flagged = {c.id for c in report.checks if c.status == CheckStatus.FAIL}
        ok = (not flagged) if case.expect_no_violation else set(case.expected_violations).issubset(flagged)
        if not ok:
            misses.append((case.case_id, sorted(flagged), case.expected_violations))
    assert not misses, misses


def test_control_cases_produce_no_violation():
    for case in NEPRA_CASES:
        if case.expect_no_violation:
            report = audit(case.bill)
            assert report.verdict == Verdict.NO_VIOLATION_FOUND, case.case_id
