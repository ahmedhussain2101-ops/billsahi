"""Complaint tests — Urdu and English, citing clauses, alleging nothing."""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.complaint.generator import build_complaints  # noqa: E402
from app.data.samples import SAMPLES, get_sample  # noqa: E402
from app.rules.engine import audit  # noqa: E402


def build(sample_id, **kw):
    sample = get_sample(sample_id)
    return build_complaints(sample.fields, audit(sample.fields), **kw)


def doc(response, lang):
    return next(c for c in response.complaints if c.lang == lang)


def test_four_documents_are_produced_by_default():
    res = build("late-reading-slab-jump")
    assert len(res.complaints) == 4
    assert {c.lang for c in res.complaints} == {"en", "ur"}


def test_english_complaint_cites_the_rule_and_the_evidence():
    res = build("late-reading-slab-jump")
    body = doc(res, "en").body
    assert "30 days or less" in body
    assert "CSM" in body or "Consumer Service Manual" in body
    assert "Evidence" in body
    assert "LESCO" in body and "NEPRA" in body


def test_urdu_complaint_is_in_urdu_and_cites_the_clause():
    res = build("late-reading-slab-jump")
    body = doc(res, "ur").body
    assert "شکایت" in body
    assert "کنزیومر سروس مینول" in body or "ٹیرف" in body
    assert "روپے" in body
    assert "نیپرا" in body


def test_complaint_states_the_rupee_amount():
    sample = get_sample("late-reading-slab-jump")
    report = audit(sample.fields)
    res = build_complaints(sample.fields, report)
    assert f"{report.overcharge.total_pkr:,.0f}" in doc(res, "en").body
    assert "اندازاً زیادہ وصولی" in doc(res, "ur").body


def test_complaint_never_alleges_fraud():
    for sample in SAMPLES:
        res = build_complaints(sample.fields, audit(sample.fields))
        for c in res.complaints:
            lowered = c.body.lower()
            assert "fraud" not in lowered.replace("does not allege fraud", "")
            assert "فراڈ کا الزام نہیں لگاتا" in c.body or "فراڈ" not in c.body


def test_complaint_says_it_is_not_legal_advice_in_both_languages():
    res = build("status-downgrade")
    assert "not legal advice" in doc(res, "en").body.lower()
    assert "قانونی مشورہ نہیں" in doc(res, "ur").body


def test_masked_complaint_hides_identity_but_still_names_the_violations():
    sample = get_sample("late-reading-slab-jump")
    res = build_complaints(sample.fields, audit(sample.fields), include_personal_details=False)
    body = doc(res, "en").body
    assert "Muhammad Ilyas" not in body
    assert "041234567930793" not in body
    assert "****" in body
    assert "billing period" in body.lower()
    assert "masked" in res.privacy_note.lower()


def test_filing_copy_includes_the_real_details_because_it_must():
    sample = get_sample("late-reading-slab-jump")
    res = build_complaints(sample.fields, audit(sample.fields), include_personal_details=True)
    body = doc(res, "en").body
    assert "Muhammad Ilyas" in body
    assert "04112510994700" in body
    assert "full details" in res.privacy_note


def test_lesco_only_request_produces_two_documents():
    res = build("late-reading-slab-jump", addressee="lesco")
    assert len(res.complaints) == 2
    assert all("LESCO" in c.addressee or "لیسکو" in c.addressee for c in res.complaints)


def test_nepra_escalation_mentions_the_prior_approach_to_the_company():
    res = build("late-reading-slab-jump", addressee="nepra")
    body = doc(res, "en").body
    assert "approached LESCO first" in body
    assert "Authority" in body


def test_clean_bill_still_produces_a_usable_letter():
    res = build("clean-protected")
    assert "corrected bill" in doc(res, "en").body.lower() or "No violation" in doc(res, "en").body
    assert res.overcharge_pkr == 0


def test_complaint_names_the_sub_division_office_printed_on_the_bill():
    from app.data.samples import get_sample
    sample = get_sample("late-reading-slab-jump")
    bill = sample.fields.model_copy(update={"sub_division": "Ichra", "consumer_id": "3368101"})
    res = build_complaints(bill, audit(bill))
    body = doc(res, "en").body
    assert "Ichra subdivision" in body
    assert "Sub-divisional Officer" in body
    assert "3368101" in body


def test_complaint_lists_the_clauses_it_cites():
    res = build("late-reading-slab-jump")
    assert res.violations_cited
    assert any("30 days" in c for c in res.violations_cited)
