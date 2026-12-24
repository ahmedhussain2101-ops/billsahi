"""BillSahi — complaint generator.

One tap turns an audit into a complaint a household can actually send: in Urdu
and in English, naming the clause, setting out the evidence, and stating the
rupee amount claimed.  Two versions are produced — one for LESCO, and one for
NEPRA if LESCO does not put it right.

Tone rules, deliberately enforced:
  * never "fraud", never "theft", never an accusation against a person;
  * always "possible violation of rule X" with the evidence shown;
  * never legal advice — the household decides whether to send it.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from ..privacy import masking
from ..schemas import (
    AuditReport,
    BillData,
    CheckResult,
    CheckStatus,
    ComplaintDocument,
    ComplaintResponse,
    Overcharge,
)
from ..tariff.loader import load_tariff

NOT_LEGAL_ADVICE_EN = (
    "This document was prepared by BillSahi from the information you supplied. It is not legal advice, and "
    "BillSahi does not allege fraud. Sending it, and the statements it contains, are your own responsibility."
)
NOT_LEGAL_ADVICE_UR = (
    "یہ دستاویز بل ساہی نے آپ کی فراہم کردہ معلومات کی بنیاد پر تیار کی ہے۔ یہ قانونی مشورہ نہیں ہے، اور بل ساہی "
    "کسی پر فراڈ کا الزام نہیں لگاتا۔ اسے بھیجنا اور اس میں درج بیانات کی ذمہ داری آپ کی اپنی ہے۔"
)

CLAUSE_UR = {
    "billing_period": "نوٹیفائیڈ ٹیرف کی شرائط — بلنگ کی مدت",
    "slab_jump": "نوٹیفائیڈ ٹیرف کی شرائط — سلیب کا اطلاق",
    "protected_lifeline_status": "ٹیرف شیڈول اینیکس اے-1 — محفوظ / لائف لائن کیٹیگری",
    "meter_snapshot": "کنزیومر سروس مینول شق 6.1.3 (شق 6.4.1 کے ساتھ)",
    "average_billing": "کنزیومر سروس مینول شق 4.3.1",
    "advance_reading": "کنزیومر سروس مینول شق 6.1.1 اور 6.4.1",
    "unusual_spike": "بل ساہی کی جانچ — بذات خود خلاف ورزی نہیں",
    "bill_arithmetic": "کنزیومر سروس مینول شق 6.4.1",
}


def _rs(v: float) -> str:
    return f"Rs {v:,.0f}"


def _rs_ur(v: float) -> str:
    return f"{v:,.0f}".translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")) + " روپے"


def _ur_digits(s: str) -> str:
    return str(s).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def _violations(report: AuditReport) -> list[CheckResult]:
    return [c for c in report.checks if c.status == CheckStatus.FAIL]


def _warnings(report: AuditReport) -> list[CheckResult]:
    return [c for c in report.checks if c.status == CheckStatus.WARNING]


def _evidence_lines_en(check: CheckResult) -> str:
    rows = []
    for ev in check.evidence:
        value = ev.value or ""
        rows.append(f"      • {ev.label}{': ' + value if value else ''}  [{ev.source}]")
    return "\n".join(rows)


def _evidence_lines_ur(check: CheckResult) -> str:
    rows = []
    for ev in check.evidence:
        value = _ur_digits(ev.value) if ev.value else ""
        rows.append(f"      • {_ur_label(ev.label)}{': ' + value if value else ''}")
    return "\n".join(rows)


UR_LABELS = {
    "Previous reading date": "پچھلی ریڈنگ کی تاریخ",
    "Present reading date": "موجودہ ریڈنگ کی تاریخ",
    "Days between readings": "دو ریڈنگز کے درمیان دن",
    "Legal maximum": "قانونی حد",
    "Billing days printed on the bill": "بل پر درج بلنگ دن",
    "Units billed": "بل کیے گئے یونٹس",
    "Billing days": "بلنگ کے دن",
    "Same usage over 30 days": "یہی استعمال 30 دن میں",
    "Slab ceiling crossed": "عبور کی گئی سلیب حد",
    "Category printed on the bill": "بل پر درج کیٹیگری",
    "Category applied": "لاگو کی گئی کیٹیگری",
    "Category the household qualifies for": "گھرانے کی حقدار کیٹیگری",
    "Snapshot printed on the bill": "بل پر موجود تصویر",
    "Snapshot legible": "تصویر واضح",
    "Reading shown in the snapshot": "تصویر میں درج ریڈنگ",
    "Reading billed": "بل کی گئی ریڈنگ",
    "Meter number on snapshot vs bill": "تصویر اور بل پر میٹر نمبر",
    "Rule": "اصول",
    "Billing type printed on the bill": "بل پر درج بلنگ کی قسم",
    "Estimated bills in a row": "مسلسل تخمینی بل",
    "Your own meter reading": "آپ کے اپنے میٹر کی ریڈنگ",
    "Date of your photo": "آپ کی تصویر کی تاریخ",
    "Reading the bill charges to": "بل جس ریڈنگ تک بنایا گیا",
    "Previous reading on the bill": "بل پر پچھلی ریڈنگ",
    "Units this month": "اس ماہ کے یونٹس",
    "Same month last year": "گزشتہ سال اسی مہینے",
    "Threshold used": "استعمال کی گئی حد",
    "Previous reading": "پچھلی ریڈنگ",
    "Present reading": "موجودہ ریڈنگ",
}


def _ur_label(label: str) -> str:
    return UR_LABELS.get(label, label)


# --------------------------------------------------------------------------
def _identity_block(bill: BillData, include_details: bool, lang: str) -> tuple[str, str]:
    name = bill.consumer_name if include_details else masking.mask_name(bill.consumer_name)
    address = bill.address if include_details else masking.mask_address(bill.address)
    ref = bill.reference_number if include_details else masking.mask_reference(bill.reference_number)
    meter = bill.meter_number if include_details else masking.mask_meter(bill.meter_number)

    sub_div = bill.sub_division or "________________________"
    conn = (bill.connection_class or "").title() or "________________________"
    en = [
        f"    Name:              {name or '________________________'}",
        f"    Address:           {address or '________________________'}",
        f"    Reference number:  {ref or '________________________'}",
        f"    Consumer ID:       {bill.consumer_id or '________________________'}",
        f"    Sub-division:      {sub_div}",
        f"    Connection:        {conn}",
        f"    Meter number:      {meter or '________________________'}",
        f"    Billing month:     {bill.billing_month or '________________________'}",
    ]
    conn_ur = {"urban": "شہری", "rural": "دیہی"}.get(bill.connection_class or "", "________________________")
    ur = [
        f"    صارف کا نام:       {name or '________________________'}",
        f"    پتہ:               {address or '________________________'}",
        f"    ریفرنس نمبر:       {_ur_digits(ref) if ref else '________________________'}",
        f"    کنزیومر آئی ڈی:    {_ur_digits(bill.consumer_id) if bill.consumer_id else '________________________'}",
        f"    سب ڈویژن:          {sub_div if bill.sub_division else '________________________'}",
        f"    کنکشن کی قسم:      {conn_ur}",
        f"    میٹر نمبر:         {_ur_digits(meter) if meter else '________________________'}",
        f"    بلنگ کا مہینہ:     {bill.billing_month or '________________________'}",
    ]
    return "\n".join(en), "\n".join(ur)


def _money_block_en(over: Overcharge) -> str:
    if over.total_pkr <= 0:
        return ("BillSahi could not compute a rupee amount from the information available. The rule violations "
                "set out below are nevertheless visible on the face of the bill, and the bill should be corrected.")
    lines = [f"    Estimated overcharge for this billing month: {_rs(over.total_pkr)}", ""]
    lines.append("    How this figure was reached:")
    if over.printed_total is not None:
        lines.append(f"      • Charges printed on the bill for this month: {_rs(over.printed_total)}")
    for step in over.steps:
        if abs(step.amount) < 0.005:
            continue
        lines.append(f"      • {step.label}: {_rs(step.amount)}")
        if step.note:
            lines.append(f"        ({step.note})")
    if over.corrected_total is not None:
        lines.append(f"      • The same month rebuilt under the rules: {_rs(over.corrected_total)}")
    lines.append("")
    lines.append(f"    Basis: {over.basis}")
    return "\n".join(lines)


def _money_block_ur(over: Overcharge) -> str:
    if over.total_pkr <= 0:
        return ("دستیاب معلومات سے بل ساہی رقم کا تعین نہیں کر سکا، تاہم نیچے درج اصولوں کی خلاف ورزی بل پر واضح ہے "
                "اور بل درست کیا جانا چاہیے۔")
    lines = [f"    اس بلنگ ماہ کے لیے اندازاً زیادہ وصولی: {_rs_ur(over.total_pkr)}", ""]
    lines.append("    یہ رقم کیسے نکالی گئی:")
    if over.printed_total is not None:
        lines.append(f"      • بل پر درج اس ماہ کے اخراجات: {_rs_ur(over.printed_total)}")
    for step in over.steps:
        if abs(step.amount) < 0.005:
            continue
        lines.append(f"      • {step.label}: {_rs_ur(step.amount)}")
    if over.corrected_total is not None:
        lines.append(f"      • اصولوں کے مطابق اسی ماہ کا درست بل: {_rs_ur(over.corrected_total)}")
    lines.append("")
    lines.append("    نوٹ: ہر تصحیح پچھلی تصحیح کے اوپر لاگو کی گئی ہے، اس لیے رقمیں دہرائی نہیں گئیں۔")
    return "\n".join(lines)


# --------------------------------------------------------------------------
def build_complaints(
    bill: BillData,
    report: AuditReport,
    include_personal_details: bool = True,
    addressee: str = "both",
    complainant_name: Optional[str] = None,
    complainant_contact: Optional[str] = None,
    complainant_address: Optional[str] = None,
) -> ComplaintResponse:
    tariff = load_tariff()
    violations = _violations(report)
    warnings = _warnings(report)
    over = report.overcharge
    today = date.today().strftime("%d %B %Y")
    today_ur = _ur_digits(date.today().strftime("%d-%m-%Y"))

    id_en, id_ur = _identity_block(bill, include_personal_details, "en")
    docs: list[ComplaintDocument] = []

    signer_en = complainant_name or (bill.consumer_name if include_personal_details else None) or "________________________"
    signer_ur = signer_en
    contact_en = complainant_contact or "________________________"
    address_en = complainant_address or (bill.address if include_personal_details else None) or "________________________"

    ref_for_subject = (
        bill.reference_number if include_personal_details else masking.mask_reference(bill.reference_number)
    ) or "__________"

    # ---------------------------------------------------------------- LESCO
    if addressee in ("lesco", "both"):
        body_en = _lesco_english(bill, report, violations, warnings, over, tariff.label, tariff.notification_summary,
                                 id_en, today, signer_en, contact_en, address_en, ref_for_subject)
        body_ur = _lesco_urdu(bill, report, violations, warnings, over, tariff.label, id_ur, today_ur,
                              signer_ur, contact_en, address_en, ref_for_subject)
        docs.append(ComplaintDocument(lang="en", title="Complaint to LESCO — English",
                                      addressee="Director Customer Services, LESCO", body=body_en))
        docs.append(ComplaintDocument(lang="ur", title="لیسکو کو شکایت — اردو",
                                      addressee="ڈائریکٹر کسٹمر سروسز، لیسکو", body=body_ur))

    # ---------------------------------------------------------------- NEPRA
    if addressee in ("nepra", "both"):
        body_en = _nepra_english(bill, report, violations, warnings, over, tariff.label, tariff.notification_summary,
                                 id_en, today, signer_en, contact_en, address_en, ref_for_subject)
        body_ur = _nepra_urdu(bill, report, violations, warnings, over, tariff.label, id_ur, today_ur,
                              signer_ur, contact_en, address_en, ref_for_subject)
        docs.append(ComplaintDocument(lang="en", title="Escalation to NEPRA — English",
                                      addressee="Registrar / Consumer Complaints, NEPRA", body=body_en))
        docs.append(ComplaintDocument(lang="ur", title="نیپرا کو اپیل — اردو",
                                      addressee="رجسٹرار / کنزیومر شکایات، نیپرا", body=body_ur))

    return ComplaintResponse(
        complaints=docs,
        overcharge_pkr=over.total_pkr,
        violations_cited=[c.rule.clause for c in violations],
        privacy_note=(
            "Your bill was read in memory and was not stored anywhere. "
            + ("This copy contains your full details so it can be filed; mask it before sharing it with anyone else."
               if include_personal_details else
               "This copy is masked: your name, address and reference number are hidden, so it is safe to share.")
        ),
        not_legal_advice=NOT_LEGAL_ADVICE_EN + "  " + NOT_LEGAL_ADVICE_UR,
    )


# --------------------------------------------------------------------------
def _lesco_english(bill, report, violations, warnings, over, tariff_label, tariff_note, id_en, today,
                   signer, contact, address, ref) -> str:
    parts: list[str] = []
    from ..reference import complaint_addressee
    addressee_line = complaint_addressee(bill.sub_division)
    office_note = (f"\n    (sub-division as printed on the bill: {bill.sub_division})" if bill.sub_division else "")
    parts.append(f"To\n    {addressee_line}\n    Lahore Electric Supply Company (LESCO){office_note}\n")
    parts.append(f"Date: {today}\n")
    parts.append(f"Subject: Complaint against excess billing — reference number {ref}, "
                 f"billing month {bill.billing_month or '________'}\n")
    parts.append("Respected Sir/Madam,")
    parts.append(
        "I write to complain about the electricity bill issued against the connection detailed below. On checking "
        "the bill against NEPRA's own rules, the following possible violations are visible on the face of the bill. "
        "I request that the bill be corrected and the excess amount adjusted.\n"
    )
    parts.append("1.  CONNECTION DETAILS\n" + id_en + "\n")

    parts.append("2.  POSSIBLE VIOLATIONS, WITH THE RULE AND THE EVIDENCE")
    if violations:
        for n, c in enumerate(violations, 1):
            parts.append(f"\n  2.{n}  {c.title} — {c.rule.clause}")
            parts.append(f"       Rule: {c.rule.text}")
            parts.append(f"       Found: {c.summary}")
            ev = _evidence_lines_en(c)
            if ev:
                parts.append("       Evidence:\n" + ev)
            if c.overcharge_pkr > 0:
                parts.append(f"       Amount attributable: {_rs(c.overcharge_pkr)} — {c.overcharge_basis}")
    else:
        parts.append("  No violation was identified by the automated check; this complaint is filed on the basis of "
                     "the readings and documents attached.\n")

    if warnings:
        parts.append("\n3.  ALSO DRAWN TO YOUR ATTENTION")
        for n, c in enumerate(warnings, 1):
            parts.append(f"  3.{n}  {c.title}: {c.summary}")

    parts.append("\n4.  AMOUNT INVOLVED\n" + _money_block_en(over) + "\n")

    parts.append("5.  RELIEF SOUGHT")
    n = 0
    for c in violations:
        if c.remedy:
            n += 1
            parts.append(f"    ({chr(96 + n)}) {c.remedy}")
    n += 1
    parts.append(f"    ({chr(96 + n)}) That the excess amount of {_rs(over.total_pkr)} be credited to my account "
                 f"or refunded, and a corrected bill be issued." if over.total_pkr > 0 else
                 f"    ({chr(96 + n)}) That a corrected bill be issued in accordance with the notified tariff and the "
                 f"Consumer Service Manual.")
    n += 1
    parts.append(f"    ({chr(96 + n)}) That the record of my consumer category be corrected so that future bills are "
                 f"raised at the correct rates.")
    n += 1
    parts.append(f"    ({chr(96 + n)}) That the meter reading snapshot for this billing month, which the company is "
                 f"required to retain for twelve months, be provided to me.")
    parts.append(
        "\nI request a written reply within the period prescribed in the Consumer Service Manual. If the matter is "
        "not resolved, I will file a complaint with NEPRA's consumer complaint forum, enclosing this letter and the "
        "company's reply.\n"
    )
    parts.append("6.  DOCUMENTS ATTACHED\n"
                 "    (1) Copy of the bill complained of\n"
                 "    (2) Photograph of the meter taken by the consumer\n"
                 "    (3) Previous bills / billing history available to the consumer\n")
    parts.append(f"Yours faithfully,\n\n    {signer}\n    {address}\n    Contact: {contact}\n")
    parts.append(f"Prepared with BillSahi — tariff configuration: {tariff_label} ({tariff_note}).\n{NOT_LEGAL_ADVICE_EN}")
    return "\n".join(parts)


def _lesco_urdu(bill, report, violations, warnings, over, tariff_label, id_ur, today_ur, signer, contact,
                address, ref) -> str:
    parts: list[str] = []
    from ..reference import complaint_addressee_ur
    ur_addressee = complaint_addressee_ur(bill.sub_division)
    ur_note = (f"\n    (سب ڈویژن، جیسا کہ بل پر درج ہے: {bill.sub_division})" if bill.sub_division else "")
    parts.append(f"بخدمت\n    {ur_addressee}\n    لاہور الیکٹرک سپلائی کمپنی (لیسکو){ur_note}\n")
    parts.append(f"تاریخ: {today_ur}\n")
    parts.append(f"موضوع: بجلی کے بل کے خلاف شکایت — ریفرنس نمبر {_ur_digits(ref)}، بلنگ ماہ {bill.billing_month or '________'}\n")
    parts.append("جنابِ عالی،")
    parts.append(
        "گزارش ہے کہ مندرجہ ذیل کنکشن پر جاری کردہ بجلی کے بل کے خلاف شکایت درج کروانا چاہتا/چاہتی ہوں۔ بل کا جائزہ "
        "نیپرا (NEPRA) کے اپنے اصولوں کے مطابق لیا گیا، جس میں درج ذیل ممکنہ خلاف ورزیاں بل کی ظاہری حالت ہی میں "
        "دکھائی دیتی ہیں۔ استدعا ہے کہ بل درست کیا جائے اور اضافی رقم ایڈجسٹ کی جائے۔\n"
    )
    parts.append("۱۔ کنکشن کی تفصیل\n" + id_ur + "\n")
    parts.append("۲۔ ممکنہ خلاف ورزیاں، اصول اور ثبوت کے ساتھ")
    if violations:
        for n, c in enumerate(violations, 1):
            parts.append(f"\n  ۲۔{_ur_digits(str(n))} {c.title_ur} — {CLAUSE_UR.get(c.id, c.rule.clause)}")
            parts.append(f"       پایا گیا: {_ur_digits(c.summary_ur)}")
            ev = _evidence_lines_ur(c)
            if ev:
                parts.append("       ثبوت:\n" + ev)
            if c.overcharge_pkr > 0:
                parts.append(f"       اس سے منسوب رقم: {_rs_ur(c.overcharge_pkr)}")
    else:
        parts.append("  خودکار جانچ میں کوئی خلاف ورزی سامنے نہیں آئی؛ یہ شکایت منسلکہ ریڈنگز اور دستاویزات کی بنیاد پر درج کی جا رہی ہے۔\n")

    if warnings:
        parts.append("\n۳۔ مزید قابلِ توجہ")
        for n, c in enumerate(warnings, 1):
            parts.append(f"  ۳۔{_ur_digits(str(n))} {c.title_ur}: {_ur_digits(c.summary_ur)}")

    parts.append("\n۴۔ شاملِ رقم\n" + _money_block_ur(over) + "\n")

    parts.append("۵۔ مطالبات")
    roman_ur = ["الف", "ب", "ج", "د", "ہ", "و"]
    n = 0
    for c in violations:
        if c.remedy_ur:
            parts.append(f"    ({roman_ur[min(n, 5)]}) {_ur_digits(c.remedy_ur)}")
            n += 1
    if over.total_pkr > 0:
        parts.append(f"    ({roman_ur[min(n, 5)]}) کہ {_rs_ur(over.total_pkr)} کی اضافی رقم میرے کھاتے میں جمع کی جائے "
                     f"یا واپس کی جائے اور درست بل جاری کیا جائے۔")
    else:
        parts.append(f"    ({roman_ur[min(n, 5)]}) کہ نوٹیفائیڈ ٹیرف اور کنزیومر سروس مینول کے مطابق درست بل جاری کیا جائے۔")
    n += 1
    parts.append(f"    ({roman_ur[min(n, 5)]}) کہ میرے صارف کی کیٹیگری کا ریکارڈ درست کیا جائے تاکہ آئندہ بل درست نرخوں پر بنیں۔")
    n += 1
    parts.append(f"    ({roman_ur[min(n, 5)]}) کہ اس بلنگ ماہ کی میٹر ریڈنگ کا سنیپ شاٹ، جو کمپنی کے لیے بارہ ماہ تک محفوظ "
                 f"رکھنا لازمی ہے، مجھے فراہم کیا جائے۔")
    parts.append(
        "\nاستدعا ہے کہ کنزیومر سروس مینول میں مقررہ مدت کے اندر تحریری جواب دیا جائے۔ اگر معاملہ حل نہ ہوا تو میں یہی "
        "خط اور کمپنی کا جواب منسلک کر کے نیپرا کے کنزیومر شکایت فورم میں شکایت درج کراؤں گا/کراؤں گی۔\n"
    )
    parts.append("۶۔ منسلکہ دستاویزات\n"
                 "    (۱) زیرِ شکایت بل کی نقل\n"
                 "    (۲) صارف کی جانب سے لی گئی میٹر کی تصویر\n"
                 "    (۳) دستیاب سابقہ بل / بلنگ کا ریکارڈ\n")
    parts.append(f"آپ کا/آپ کی،\n\n    {signer}\n    {address}\n    رابطہ نمبر: {_ur_digits(contact)}\n")
    parts.append(f"بل ساہی کی مدد سے تیار کردہ — ٹیرف ترتیب: {tariff_label}۔\n{NOT_LEGAL_ADVICE_UR}")
    return "\n".join(parts)


# --------------------------------------------------------------------------
def _nepra_english(bill, report, violations, warnings, over, tariff_label, tariff_note, id_en, today,
                   signer, contact, address, ref) -> str:
    parts: list[str] = []
    parts.append("To\n    The Registrar / Consumer Complaints\n    National Electric Power Regulatory Authority "
                 "(NEPRA)\n")
    parts.append(f"Date: {today}\n")
    parts.append(f"Subject: Complaint against LESCO regarding excess billing — reference number {ref}, "
                 f"billing month {bill.billing_month or '________'}\n")
    parts.append("Respected Sir/Madam,")
    parts.append(
        "The complainant holds the domestic connection detailed below, served by LESCO. The bill for the month stated "
        "was raised in a manner that appears to violate the notified tariff terms and the Consumer Service Manual. "
        "The matter is being placed before the Authority on the following facts.\n"
    )
    parts.append("1.  COMPLAINANT AND CONNECTION\n" + id_en + "\n")
    parts.append("2.  PROVISIONS INVOKED AND FACTS")
    if violations:
        for n, c in enumerate(violations, 1):
            parts.append(f"\n  2.{n}  {c.rule.clause} ({c.rule.source})")
            parts.append(f"       Provision: {c.rule.text}")
            parts.append(f"       Facts: {c.summary}")
            ev = _evidence_lines_en(c)
            if ev:
                parts.append("       Evidence:\n" + ev)
            if c.overcharge_pkr > 0:
                parts.append(f"       Loss claimed under this head: {_rs(c.overcharge_pkr)} — {c.overcharge_basis}")
    else:
        parts.append("  The complaint rests on the readings and documents enclosed; the specific provisions are "
                     "those set out in the Consumer Service Manual and the notified tariff terms.\n")
    parts.append("\n3.  LOSS CLAIMED\n" + _money_block_en(over) + "\n")
    parts.append(
        "4.  PREVIOUS APPROACH TO THE COMPANY\n"
        "    The complainant approached LESCO first, as required. A copy of that complaint, and of the company's "
        "reply or the proof that no reply was received, is attached.\n"
    )
    parts.append("5.  RELIEF SOUGHT FROM THE AUTHORITY\n"
                 "    (a) Direction to LESCO to re-issue the bill in accordance with the notified tariff and the "
                 "Consumer Service Manual;\n"
                 f"    (b) Refund or adjustment of {_rs(over.total_pkr)} excess charged;\n"
                 "    (c) Correction of the consumer's category record for subsequent billing months;\n"
                 "    (d) Production of the meter reading snapshot retained by the company for this billing month.\n"
                 if over.total_pkr > 0 else
                 "5.  RELIEF SOUGHT FROM THE AUTHORITY\n"
                 "    (a) Direction to LESCO to re-issue the bill in accordance with the notified tariff and the "
                 "Consumer Service Manual;\n"
                 "    (b) Correction of the consumer's category record for subsequent billing months;\n"
                 "    (c) Production of the meter reading snapshot retained by the company for this billing month.\n")
    parts.append("6.  ANNEXURES\n"
                 "    (1) Copy of the bill complained of\n"
                 "    (2) Copy of the complaint filed with LESCO and its acknowledgement\n"
                 "    (3) Company's reply, if any\n"
                 "    (4) Photograph of the meter and previous bills\n")
    parts.append(f"Yours faithfully,\n\n    {signer}\n    {address}\n    Contact: {contact}\n")
    parts.append(f"Prepared with BillSahi — tariff configuration: {tariff_label} ({tariff_note}).\n{NOT_LEGAL_ADVICE_EN}")
    return "\n".join(parts)


def _nepra_urdu(bill, report, violations, warnings, over, tariff_label, id_ur, today_ur, signer, contact,
                address, ref) -> str:
    parts: list[str] = []
    parts.append("بخدمت جناب رجسٹرار / کنزیومر شکایات\n    نیشنل الیکٹرک پاور ریگولیٹری اتھارٹی (نیپرا)\n")
    parts.append(f"تاریخ: {today_ur}\n")
    parts.append(f"موضوع: لیسکو کے خلاف زیادہ بلنگ کی شکایت — ریفرنس نمبر {_ur_digits(ref)}، "
                 f"بلنگ ماہ {bill.billing_month or '________'}\n")
    parts.append("جنابِ عالی،")
    parts.append(
        "گزارش ہے کہ گزارش دہندہ کے پاس لیسکو کا گھریلو کنکشن ہے، جس کی تفصیل ذیل میں درج ہے۔ زیرِ بحث مہینے کا بل "
        "ایسے طریقے سے بنایا گیا ہے جو نوٹیفائیڈ ٹیرف کی شرائط اور کنزیومر سروس مینول کی خلاف ورزی معلوم ہوتا ہے۔ "
        "معاملہ مندرجہ ذیل حقائق کی بنیاد پر اتھارٹی کی خدمت میں پیش کیا جا رہا ہے۔\n"
    )
    parts.append("۱۔ گزارش دہندہ اور کنکشن کی تفصیل\n" + id_ur + "\n")
    parts.append("۲۔ متعلقہ شقیں اور حقائق")
    if violations:
        for n, c in enumerate(violations, 1):
            parts.append(f"\n  ۲۔{_ur_digits(str(n))} {CLAUSE_UR.get(c.id, c.rule.clause)}")
            parts.append(f"       حقائق: {_ur_digits(c.summary_ur)}")
            ev = _evidence_lines_ur(c)
            if ev:
                parts.append("       ثبوت:\n" + ev)
            if c.overcharge_pkr > 0:
                parts.append(f"       اس مد میں دعویٰ کی گئی رقم: {_rs_ur(c.overcharge_pkr)}")
    else:
        parts.append("  شکایت منسلکہ ریڈنگز اور دستاویزات پر مبنی ہے؛ متعلقہ شقیں کنزیومر سروس مینول اور نوٹیفائیڈ "
                     "ٹیرف کی شرائط میں درج ہیں۔\n")
    parts.append("\n۳۔ دعویٰ کی گئی رقم\n" + _money_block_ur(over) + "\n")
    parts.append(
        "۴۔ کمپنی سے رجوع\n"
        "    گزارش دہندہ نے سب سے پہلے لیسکو سے رجوع کیا، جیسا کہ لازمی ہے۔ اس شکایت کی نقل، اور کمپنی کے جواب یا "
        "جواب نہ ملنے کا ثبوت، منسلک ہے۔\n"
    )
    if over.total_pkr > 0:
        parts.append(
            "۵۔ اتھارٹی سے استدعا\n"
            "    (الف) لیسکو کو ہدایت دی جائے کہ بل نوٹیفائیڈ ٹیرف اور کنزیومر سروس مینول کے مطابق دوبارہ جاری کرے؛\n"
            f"    (ب) {_rs_ur(over.total_pkr)} کی اضافی رقم کی واپسی یا کھاتے میں ایڈجسٹمنٹ؛\n"
            "    (ج) آئندہ مہینوں کے لیے صارف کی کیٹیگری کا ریکارڈ درست کیا جائے؛\n"
            "    (د) اس بلنگ ماہ کا میٹر ریڈنگ سنیپ شاٹ، جو کمپنی نے محفوظ رکھا ہے، پیش کیا جائے۔\n"
        )
    else:
        parts.append(
            "۵۔ اتھارٹی سے استدعا\n"
            "    (الف) لیسکو کو ہدایت دی جائے کہ بل نوٹیفائیڈ ٹیرف اور کنزیومر سروس مینول کے مطابق دوبارہ جاری کرے؛\n"
            "    (ب) آئندہ مہینوں کے لیے صارف کی کیٹیگری کا ریکارڈ درست کیا جائے؛\n"
            "    (ج) اس بلنگ ماہ کا میٹر ریڈنگ سنیپ شاٹ، جو کمپنی نے محفوظ رکھا ہے، پیش کیا جائے۔\n"
        )
    parts.append("۶۔ منسلکات\n"
                 "    (۱) زیرِ شکایت بل کی نقل\n"
                 "    (۲) لیسکو میں درج کرائی گئی شکایت کی نقل اور رسید\n"
                 "    (۳) کمپنی کا جواب، اگر موصول ہوا ہو\n"
                 "    (۴) میٹر کی تصویر اور سابقہ بل\n")
    parts.append(f"آپ کا/آپ کی،\n\n    {signer}\n    {address}\n    رابطہ نمبر: {_ur_digits(contact)}\n")
    parts.append(f"بل ساہی کی مدد سے تیار کردہ — ٹیرف ترتیب: {tariff_label}۔\n{NOT_LEGAL_ADVICE_UR}")
    return "\n".join(parts)
