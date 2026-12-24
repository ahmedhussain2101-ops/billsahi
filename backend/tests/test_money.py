"""Money engine tests.

Every rupee this product shows is produced by app.rules.money, so it is tested
harder than anything else here.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.rules import money  # noqa: E402
from app.schemas import BillData, Category  # noqa: E402
from app.tariff.loader import load_tariff  # noqa: E402

TARIFF = load_tariff()


def ctx_for(**kw):
    return money.build_rate_context(BillData(**kw), TARIFF)


# ---------------------------------------------------------------- slab maths
def test_unprotected_pays_the_slab_rate_on_every_unit():
    cfg = TARIFF.category("unprotected")
    amount, lines = money.energy_charge(250, cfg)
    assert amount == pytest.approx(250 * 33.10)
    assert len(lines) == 1


def test_protected_gets_the_benefit_of_one_previous_slab():
    cfg = TARIFF.category("protected")
    amount, lines = money.energy_charge(150, cfg)
    assert amount == pytest.approx(100 * 10.54 + 50 * 13.01)
    assert len(lines) == 2


def test_protected_under_100_units_uses_the_first_slab_only():
    cfg = TARIFF.category("protected")
    amount, _ = money.energy_charge(80, cfg)
    assert amount == pytest.approx(80 * 10.54)


def test_lifeline_is_charged_flat_by_band():
    cfg = TARIFF.category("lifeline")
    assert money.energy_charge(40, cfg)[0] == pytest.approx(40 * 3.95)
    assert money.energy_charge(80, cfg)[0] == pytest.approx(80 * 7.74)


def test_units_past_the_200_cliff_cost_dramatically_more():
    """The whole reason this product exists: one unit can multiply a bill."""
    ctx = ctx_for(sanctioned_load_kw=1.0)
    protected = money.compute_bill(200, "protected", TARIFF, ctx).total
    unprotected = money.compute_bill(201, "unprotected", TARIFF, ctx).total
    assert unprotected > protected * 1.7, (protected, unprotected)


def test_forced_slab_keeps_the_category_rules_intact():
    """Forcing the band must not strip a protected household of its slab benefit."""
    cfg = TARIFF.category("protected")
    natural, _ = money.energy_charge(150, cfg)
    forced, _ = money.energy_charge(150, cfg, force_slab_index=1)
    assert forced == pytest.approx(natural)


def test_forced_slab_charges_lower_units_at_the_billed_rate():
    cfg = TARIFF.category("lifeline")
    forced, _ = money.energy_charge(48.9, cfg, force_slab_index=1)
    assert forced == pytest.approx(48.9 * 7.74, abs=0.01)  # rounded to paisa


def test_slab_boundary_crossed():
    assert money.slab_boundary_crossed(187, 212, TARIFF, "unprotected") == 200
    assert money.slab_boundary_crossed(150, 180, TARIFF, "unprotected") is None
    assert money.slab_boundary_crossed(49, 62, TARIFF, "lifeline") == 50


# ---------------------------------------------------------------- whole bills
def test_lifeline_bill_carries_no_adjustments_or_taxes():
    ctx = ctx_for(sanctioned_load_kw=1.0)
    b = money.compute_bill(50, "lifeline", TARIFF, ctx)
    assert b.total == pytest.approx(50 * 3.95)
    assert any("exempt" in n for n in b.notes)


def test_fixed_charges_scale_with_sanctioned_load():
    small = ctx_for(sanctioned_load_kw=1.0)
    big = ctx_for(sanctioned_load_kw=3.0)
    a = money.compute_bill(150, "protected", TARIFF, small)
    b = money.compute_bill(150, "protected", TARIFF, big)
    assert b.total > a.total
    fixed_a = next(l.amount for l in a.lines if l.label == "Fixed charges")
    fixed_b = next(l.amount for l in b.lines if l.label == "Fixed charges")
    assert fixed_b == pytest.approx(fixed_a * 3)


def test_fixed_charge_is_excluded_when_load_is_unknown():
    ctx = ctx_for()
    b = money.compute_bill(150, "protected", TARIFF, ctx)
    assert not any(l.label == "Fixed charges" for l in b.lines)
    assert any("sanctioned load not read" in n for n in b.notes)


def test_rates_printed_on_the_bill_win_over_the_config():
    # a bill whose own printed figures are internally consistent at 1.5% duty and 18% GST
    ctx = ctx_for(fca_per_unit_printed=1.0, qta_per_unit_printed=0.5, energy_charges=5000.0,
                  electricity_duty=75.0, gst=913.5)
    assert ctx.fca_per_unit == 1.0
    assert ctx.qta_per_unit == 0.5
    assert ctx.duty_percent == pytest.approx(1.5, abs=0.01)
    assert ctx.gst_percent == pytest.approx(18.0, abs=0.01)
    assert "bill" in ctx.sources_used


def test_the_household_pays_its_own_tax_rate_not_ours():
    """If a bill prints an unusual duty rate, the estimate follows the bill."""
    ctx = ctx_for(energy_charges=2000.0, electricity_duty=100.0, gst=378.0)
    assert ctx.duty_percent == pytest.approx(5.0, abs=0.01)


def test_absurd_derived_tax_rates_are_rejected():
    """A misread duty figure must not be allowed to distort the whole estimate."""
    ctx = ctx_for(energy_charges=100.0, electricity_duty=9999.0, gst=None)
    assert ctx.duty_percent == TARIFF["taxes"]["electricity_duty_percent"]


# ---------------------------------------------------------------- printed totals
def test_arrears_and_instalments_are_removed_before_comparing():
    bill = BillData(total_payable=12000, arrears=2000, installments=500, late_payment_surcharge=100)
    assert money.printed_current_charges(bill) == pytest.approx(9400)
    assert "arrears" in money.printed_current_charges_note(bill)


def test_payable_within_due_date_is_preferred():
    bill = BillData(total_payable=12500, payable_within_due_date=10900)
    assert money.printed_current_charges(bill) == pytest.approx(10900)


def test_printed_current_charges_is_none_when_nothing_was_read():
    assert money.printed_current_charges(BillData()) is None


# ---------------------------------------------------------------- entitlement
def test_protected_entitlement_from_six_month_history():
    bill = BillData(units_history_last6=[150, 160, 170, 180, 155, 165])
    assert money.entitled_category(bill, TARIFF)[0] == "protected"


def test_unprotected_entitlement_when_history_exceeds_200():
    bill = BillData(units_history_last6=[150, 260, 170, 180, 155, 165])
    assert money.entitled_category(bill, TARIFF)[0] == "unprotected"


def test_lifeline_entitlement_from_load_and_usage():
    bill = BillData(sanctioned_load_kw=1.0, connection_phase="single",
                    units_history_last6=[45, 48, 44, 50, 41, 47])
    assert money.entitled_category(bill, TARIFF)[0] == "lifeline"


def test_lifeline_is_not_granted_on_a_three_phase_connection():
    bill = BillData(sanctioned_load_kw=1.0, connection_phase="three",
                    units_history_last6=[45, 48, 44, 50, 41, 47])
    assert money.entitled_category(bill, TARIFF)[0] != "lifeline"


def test_protected_household_lawfully_above_200_units_is_correctly_unprotected():
    """The false-positive guard: a correct bill must never be called a violation."""
    cat, reason, _ = money.effective_entitlement("protected", 230, TARIFF)
    assert cat == "unprotected"
    assert "above the protected limit" in reason


def test_protected_status_survives_when_a_lawful_month_stays_under_200():
    cat, _, _ = money.effective_entitlement("protected", 187, TARIFF)
    assert cat == "protected"


def test_lifeline_household_above_100_units_falls_back_to_protected():
    cat, reason, _ = money.effective_entitlement("lifeline", 120, TARIFF)
    assert cat == "protected"
    assert "lifeline limit" in reason


def test_category_names_are_readable():
    assert money.category_name("protected", TARIFF) == "Protected"
    assert money.category_name("unknown", TARIFF) == "Not stated on the bill"


def test_category_enum_values_match_the_tariff_config():
    for member in Category:
        if member is not Category.UNKNOWN:
            assert member.value in TARIFF.categories


def test_embedded_tariff_matches_the_json_file_exactly():
    """The deployed copy and the source of truth must never drift apart."""
    import json
    from app.tariff._embedded import EMBEDDED_TARIFFS
    from app.tariff.loader import DEFAULT_TARIFF_FILE, TARIFF_DIR
    on_disk = json.loads((TARIFF_DIR / DEFAULT_TARIFF_FILE).read_text(encoding="utf-8"))
    assert EMBEDDED_TARIFFS[DEFAULT_TARIFF_FILE] == on_disk, (
        "Run: python scripts/make_embedded_tariff.py"
    )


def test_tariff_loads_even_when_the_json_file_is_missing(tmp_path, monkeypatch):
    """A serverless host that bundles imports rather than data files must still price a bill."""
    from app.tariff import loader
    monkeypatch.setattr(loader, "TARIFF_DIR", tmp_path)   # an empty directory, as on a broken deploy
    loader.load_tariff.cache_clear()
    try:
        tariff = loader.load_tariff()
        assert tariff.legal_max_billing_days == 30
        assert "protected" in tariff.categories
    finally:
        loader.load_tariff.cache_clear()
