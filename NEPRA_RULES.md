# The NEPRA rules BillSahi uses

A reference sheet for the team and for judges. Everything here is taken from the code in
`backend/app/rules/checks.py` and `backend/app/tariff/nepra_domestic_2026-12.json`.

---

## 1. The two rulebooks we rely on

| Source | What it is |
|---|---|
| **NEPRA Consumer Service Manual (CSM)** — revised, circulated to all DISCOs on **26 November 2025** | The rulebook that binds LESCO and every other distribution company. Sets out what a bill must contain, how meters must be read, and what happens when a meter is defective. |
| **NEPRA's notified residential tariff, Annex A-1** — **S.R.O. No. 279(I)/2026 dated 12 February 2026** (determination TRF-100 of 11.02.2026), plus the fuel and quarterly adjustments notified for the **December 2026 – February 2027** quarter | The rates, the slabs, who counts as protected or lifeline, and the tariff terms including the definition of a billing month. |

A third document supplies the evidence that these rules are being broken in practice:

| Source | What it gives us |
|---|---|
| **NEPRA's Excessive Billing Inquiry Report** (hearing 10.09.2023) | NEPRA's own findings, in its own words, on readings taken beyond 30 days, missing and mismatched meter snapshots, and consumers being moved out of the protected category. |

---

## 2. The seven NEPRA rules we check — and one that is ours

### ① Billing period — *tariff terms & conditions*

> **Quoted from NEPRA's inquiry:** *"As per the notified tariff terms and conditions, billing period means a
> billing month of 30 days or less reckoned from the date of last meter reading."*

**How BillSahi uses it:** counts the days between the two reading dates printed on the bill. More than
30 days is flagged. Units are then prorated as `units × 30 ÷ actual days`.

**Why it matters:** NEPRA found readings taken "beyond billing cycle of 30 days, which resulted in
undue/inflated charging of upper slab bills to the less user consumer(s) hence, changing category from
protected to un-protected."

---

### ② Slab application — *tariff terms, read with the billing-period rule*

**The rule:** units are charged at the rate of the slab the month's consumption falls in — and a
billing month may not exceed 30 days. Un-protected consumers pay that slab's rate on **every** unit.

**How BillSahi uses it:** scales the billed units to a lawful 30-day month. If the scaled figure sits
below a slab ceiling that the billed units crossed, the bill is flagged and the difference priced.

---

### ③ Protected and lifeline classification — *Annex A-1 of the tariff schedule*

**The rule:** a residential consumer who used **200 units or less in each of the last six billing
months** is a *protected* consumer. A single-phase consumer with a **sanctioned load up to 1 kW**
using up to **100 units** is a *lifeline* consumer.

**Quoted from NEPRA's inquiry** on the harm caused: *"change of status from protected to unprotected,
from lower slab to higher slab and from life line to non-life line etc."*

**How BillSahi uses it:** reads the twelve-month history the bill is required to print (CSM 6.4.1),
derives the last six months, works out which category the household qualifies for, and compares it
with the category actually billed.

**The guard we built in:** a household that *lawfully* used more than 200 units in a proper 30-day month
is correctly billed un-protected — so BillSahi does **not** flag it. There is a test for this. A tool
that accuses correctly-issued bills has no standing when it accuses wrong ones.

---

### ④ Meter snapshot — *CSM 6.1.3, read with 6.4.1*

> **Quoted from NEPRA's inquiry:** *"Clause 6.1.3 of CSM makes it mandatory for meter readers to take
> snapshots of meter readings through mobile/ hand held units."*

**The rule:** the bill must carry a legible photograph of the meter reading.

**Discrepancies NEPRA itself listed:** bills *"without snap"*, snaps *"without meter date or reading"*,
*"mismatch between snap & bill"*, *"mismatch between readings of bill & snaps"*, *"bills where meter no.
is not clear"*.

**How BillSahi uses it:** flags a snapshot that is missing, illegible, carries a different meter number,
or shows a reading that does not match the reading billed.

---

### ⑤ Endless average billing — *CSM 4.3.1*

**The rule:** where a meter is defective or burnt, the consumer may be billed on average for **at most
two months** — the higher of the same month last year or the average of the last eleven months — and
the meter must be **replaced within two billing cycles**.

**How BillSahi uses it:** flags more than two consecutive estimated bills, and where the history allows,
recomputes the bill on the CSM 4.3.1 basis.

---

### ⑥ Charging beyond the meter — *CSM 6.1.1 and 6.4.1*

> **Quoted from NEPRA's inquiry:** *"Clause 6.1.1 of Consumer Service Manual (CSM), meter reading of all
> consumers are required to be carried out on routine basis each month to record the consumption of
> electricity."*

**The rule:** readings are taken every month, and the bill must show the present reading, the previous
reading and the total units. A consumer cannot be charged for units the meter has not recorded.

**How BillSahi uses it:** compares the bill against a photograph of the household's own meter. If the
meter shows less than the bill charges, it is flagged and the units corrected.

---

### ⑦ Bill arithmetic — *CSM 6.4.1*

**The rule:** the bill must show the previous reading, the present reading, and the total units consumed
during the billing period.

**How BillSahi uses it:** checks that units billed = present reading − previous reading. *(This is the
eighth check — the seven above are the ones named in our proposal; we added this one because it is on
the face of every bill and costs nothing to verify.)*

---

### ⑧ Unusual spike — **our heuristic, not a NEPRA rule**

**What it is:** a month more than 1.5× the same month last year.

**Important:** this is labelled in the interface as *BillSahi heuristic — not a NEPRA rule*, it can
only ever produce a **warning**, and it can never add a single rupee to a claim. It exists to prompt a
household to go and look at their meter.

---

## 3. The rates themselves, and where they come from

All rates live in one dated file — `backend/app/tariff/nepra_domestic_2026-12.json` — never in code.

| Category | Who qualifies | Slab treatment | Rates (Rs/unit) | Fixed charge |
|---|---|---|---|---|
| **Lifeline** | Single-phase, load ≤ 1 kW, ≤ 100 units | Flat by band — no slab benefit | ≤50: **3.95** · 51–100: **7.74** | none |
| **Protected** | ≤ 200 units in each of the last six months | Benefit of **one previous slab** | 1–100: **10.54** · 101–200: **13.01** | Rs 200 / 300 per kW |
| **Un-protected** | Everyone else | Slab rate applies to **all** units | 22.44 · 28.91 · 33.10 · 36.46 · 38.95 · 40.22 · 41.85 · above 700: **47.20** | Rs 275–675 per kW |

**Adjustments applied on top** (used only when the bill does not print its own): fuel cost adjustment
Rs 2.86/unit, quarterly adjustment Rs 1.1948/unit, FC surcharge Rs 3.23/unit (Rs 0.43 protected).
**Taxes:** electricity duty 1.5%, GST 18%, PTV fee Rs 35, income tax 7.5% for non-filers above Rs 25,000.

---

## 4. Rules we cite but do **not** check — be honest about this

Our tariff config lists CSM clauses **6.2** (percentage check for charging actual consumption),
**9.1.3** (order of methods for detection bills) and **13.5** (complaint handling). **BillSahi does not
implement a check on these.** Clause 13.5 is referred to indirectly in the complaint template, which
asks for a reply "within the period prescribed in the Consumer Service Manual."

If a judge asks "do you check clause 6.2?" — the honest answer is *"No. We cite the manual, but we check
these seven. Adding 6.2 is next."*

---

## 5. How to answer "is that the exact wording of the clause?"

Be precise here, because it is the one place you could be caught out:

* **Verbatim quotations** — the billing-period definition, clause 6.1.1 and 6.1.3 wording, and the list
  of snapshot discrepancies — are quoted from **NEPRA's Excessive Billing Inquiry Report**, which we
  read directly. Quote these with confidence.
* **Everything else** in the rule citations is a **plain-language summary** of the clause, not a
  verbatim quotation. Say "clause 4.3.1 *requires*" rather than "clause 4.3.1 *says verbatim*".
* Before a real complaint is filed, the exact current wording must be taken from the CSM as published
  on NEPRA's own website. The tariff config file says this in its `must_be_confirmed_before_filing`
  list, and the app shows it to users.

---

## 6. The one-line answer

> "We check the bill against NEPRA's Consumer Service Manual and its notified tariff: a 30-day billing
> month, correct slab and protected/lifeline classification, a legible meter snapshot, no more than two
> months of average billing, and no charging beyond what the meter has recorded. Every flag names the
> clause it rests on and shows the evidence next to it."
