# BillSahi — بل ساہی

**Is your electricity bill legal? Now you can check.**

BillSahi reads a LESCO electricity bill, checks it against NEPRA's own rules, shows the evidence
next to every finding, works out the rupees, and writes the complaint in Urdu and English — citing
the clause, ready to send.

> **AI reads the bill. Rules make the decision.**
>
> A language model is good at reading a messy bill photo. It is not something a household should have
> to trust on whether they were cheated. So the model only extracts fields into a strict schema, and
> every verdict comes from explicit rules that can be tested and explained.

Built for **HackX 2026, SPADES, LUMS** by *The Mickey Mouse Clubhouse*.

---

## Run it

```bash
pip install -r requirements-local.txt   # everything: OCR, sample generation, tests
python scripts/make_sample_bills.py     # generates the sample LESCO bills (PDF + PNG)
./run.sh                                # or: PYTHONPATH=backend python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Deploying to Vercel instead? See **[VERCEL.md](VERCEL.md)** — the repository is already set up for it.

Open <http://localhost:8000>. The app, the API and the sample bills are all served from one process.

```bash
PYTHONPATH=backend python -m pytest backend/tests -q     # 178 tests
PYTHONPATH=backend python scripts/run_nepra_eval.py       # agreement with NEPRA's findings
```

**No API key is required.** With no `ANTHROPIC_API_KEY` the app reads bills with local OCR
(`rapidocr-onnxruntime`, installed by `requirements-local.txt`) or from a PDF's own text layer, and a
six-field manual form is always available. Set `ANTHROPIC_API_KEY` (see `.env.example`) and Claude
Haiku reads the bill instead — well under one rupee per bill. The rule engine is identical either way.

---

## What it does

1. **Upload** — photo or PDF of the bill. A photo of the household's own meter is optional.
2. **Audit** — every check passes or fails against a *named rule*, with the evidence beside it, and the
   overcharge worked out in rupees, line by line.
3. **Act** — one tap produces a complaint in Urdu and English that cites the clause, ready for LESCO,
   and for NEPRA if LESCO does not fix it.

Supporting tools are deliberately narrow and honest:

* **Duplicate bill shortcut** — a link to LESCO/PITC's official duplicate-bill portal
  (`bill.pitc.com.pk/lescobill`) for households who know only their reference number. BillSahi does
  not scrape that portal; the downloaded PDF is read by the same extractor as any other PDF.
* **Earlier-bills history** — up to four earlier bills may be supplied in the same session. Their
  usage months are merged into the current bill's history, which strengthens the CSM 4.3.1
  consecutive-estimated-billing check and the same-month-last-year comparison. Nothing is fetched
  from LESCO and nothing is stored.
* **Reference-number check** — validates the verified outer format (14 digits, optional U/R suffix)
  and classifies urban/rural. Published guides disagree on what the internal digit groups mean, so
  BillSahi does not guess a subdivision office from them; the subdivision **name printed on the bill**
  is used for addressing the complaint.
* **Extraction validation** — every read is cross-checked (readings vs units, date order and
  plausibility, reference-number length, believable rupee ranges). Questionable fields are lowered
  in confidence and shown to the household. If units are unreadable but both readings are clear,
  units may be derived and are labelled as derived.

### The checks

| Check | Fails when | Rule |
|---|---|---|
| Billing period | More than 30 days between readings | Notified tariff terms & conditions |
| Slab jump | Usage scaled to 30 days stays under a slab ceiling that the billed units cross | Follows from the above |
| Protected / lifeline status | Qualifying usage billed in a dearer category | Tariff schedule, Annex A-1 |
| Meter snapshot | Missing, illegible, or different from the billed reading | CSM 6.1.3, read with 6.4.1 |
| Average billing | More than two consecutive estimated bills | CSM 4.3.1 |
| Advance reading | The household's own meter shows less than was billed | CSM 6.1.1 / 6.4.1 |
| Unusual spike | Over 1.5× the same month last year — **warning only, never a claim** | Our heuristic |
| Bill arithmetic | Units billed ≠ present reading − previous reading | CSM 6.4.1 |

Each check returns a status, the rule it applied, plain-language summaries in **both English and
Urdu**, the evidence it used, the rupees attributable to it, what to ask the company for, and a
confidence level.

---

## How the money is worked out

This is the part most likely to be wrong in a tool like this, so it is the part built most carefully.

* **Nothing is hard-coded.** Every rate comes from a dated config file,
  `backend/app/tariff/nepra_domestic_2026-12.json`, taken from the notified schedule
  (S.R.O. 279(I)/2026 of 12 February 2026, with the FCA and QTA notified for the December 2026 –
  February 2027 quarter). The file records its sources, what was verified, and what must be confirmed
  before a complaint is filed. Swapping in a new notification means replacing one JSON file.
* **The bill beats the config.** If the consumer's own bill prints a rate, a fuel adjustment, a duty
  or a GST amount, the estimate is derived *from their bill*, not from our defaults. Every fallback to
  the config is recorded and shown to the user.
* **Only this month is compared.** Arrears, instalments and late-payment surcharges are stripped from
  both sides, so an old unpaid balance can never be presented as an overcharge.
* **Corrections are sequential and additive.** They are applied in a fixed order — billing period →
  slab → category → reading evidence → CSM average — each one on top of the last. The rupees each
  check is responsible for therefore add up *exactly* to the total. There is a test for this, on every
  sample bill.
* **The claim is capped at what was actually charged**, and every figure is labelled an estimate with
  its basis shown.
* **Reconstruction guard** — BillSahi rebuilds the bill *as issued*. If that reconstruction differs
  from the printed total by more than a small tolerance, or if the apparent claim is smaller than
  that tolerance, no rupee amount is claimed. Rule findings can still stand on their own evidence;
  a phantom small overcharge caused by one misread tax line is exactly what this prevents.

### One worked example

A family in Ichhra, 212 units billed over a 34-day cycle, billed un-protected:

```
Charges printed on the bill this month                     Rs 10,989.20
  Extra days in the billing cycle (34 days against 30)      Rs  1,306.31
  Pushed into a more expensive slab by the extra days       Rs    938.75
  Wrong consumer category — Un-protected instead of Protected Rs 4,485.41
The same month, rebuilt under the rules                     Rs  4,258.73
Estimated overcharge                                        Rs  6,730.47
```

Every line is one rule, cited, with its evidence.

---

## Architecture

```
frontend/           mobile-first, bilingual, no framework, no CDN, works offline
backend/app/
  schemas.py        BillData — the ONLY thing an AI model is ever asked to produce
  tariff/           the dated NEPRA config + loader
  rules/
    money.py        slab maths, bill reconstruction, entitlement — every rupee
    checks.py       the checks: pure, testable, each citing its rule
    engine.py       the audit: deterministic, offline, same input → same output
  extract/
    prompt.py       the transcription prompt (the model is given no latitude)
    claude.py       Claude Haiku reader, used when ANTHROPIC_API_KEY is set
    ocr.py          local OCR + PDF text layer
    parser.py       deterministic LESCO label parser (English and Urdu digits)
    validate.py     cross-checks readings, dates, units, reference format and money ranges
    service.py      picks a reader, validates the result, always degrades gracefully
  history.py        merges user-supplied earlier bills into usage history
  reference.py      honest LESCO reference-number decoding (format + U/R only)
  complaint/        Urdu + English complaint generator
  privacy/          masking — name, address, reference, meter number
  data/             sample bills, NEPRA-derived regression cases
  main.py           FastAPI
backend/tests/      178 tests
scripts/            sample-bill generator, NEPRA agreement harness, public/ sync
api/index.py        Vercel entry point   ·   vercel.json   ·   public/ (what Vercel serves)
```

**API**

| Endpoint | What it does |
|---|---|
| `POST /api/extract` | Photo or PDF → `BillData` + per-field confidence |
| `POST /api/extract/meter` | The household's own meter photo (optional evidence) |
| `POST /api/history` | Current fields + earlier bill files → current fields with merged history |
| `POST /api/reference` | Reference number → verified format/U-R classification (no guessed subdivision) |
| `GET /api/duplicate-bill-link` | Official PITC duplicate-bill portal URL and instructions |
| `POST /api/audit` | Fields → full audit report (the rules run here) |
| `POST /api/audit/masked` | The same report with every identifier masked |
| `POST /api/complaint` | Urdu + English complaints, with the audit |
| `POST /api/complaint/text` | The same as a plain-text download |
| `GET /api/samples`, `/api/samples/{id}`, `/api/samples/{id}/pdf` | Built-in example bills |
| `GET /api/nepra-cases` | The regression cases and the current agreement rate |
| `GET /api/about`, `/api/health` | Rules, sources, tariff config, reader in use |

---

## Evidence: we test it against the regulator

NEPRA publishes its findings on overbilling. `backend/app/data/nepra_cases.py` holds twelve cases built
from findings NEPRA has placed on record — readings beyond 30 days moving consumers out of the protected
category, lifeline homes pushed above 50 units, bills without snapshots, snapshots that do not match the
billed reading, unclear meter numbers, endless estimated billing, charging beyond the meter, billing
cycles of 30 to 40 days, and units that the two printed readings do not support — plus two control cases
where the bill is correct.

```
$ PYTHONPATH=backend python scripts/run_nepra_eval.py
BillSahi flagged the same violation NEPRA found in 12 of 12 cases — 100% agreement.
```

**Read that number honestly.** These cases are *reconstructions* of NEPRA's published findings, so a
100% score shows the engine implements the rules correctly — it is **not yet independent validation**.
The proposal commits the team to turning 10–15 *actual* published Complaints Resolution Committee
decisions against LESCO into test cases; this harness is the machinery that number will be produced
with. Drop the real decisions into `NEPRA_CASES` in the same shape and the same command prints the real
number. Report whatever it is — that is the entire point of measuring it.

---

## Safeguards

* **Privacy** — bills are processed in memory and never stored; name, address, reference number and
  meter number are masked in every report (there is a test that fails the build if any of them leaks);
  no sign-up, no CNIC, no analytics, no request-body logging, `Cache-Control: no-store` everywhere.
  The unmasked details appear in exactly one place: the complaint the household chooses to generate.
* **No accusations** — BillSahi never says "fraud". It says "possible violation of rule X" and shows the
  evidence. There is a test that fails the build if the word appears in a report.
* **Uncertainty is visible** — any field read below 0.75 confidence is shown to the household to
  confirm, and the report is marked provisional until they do.
* **Works without AI** — local OCR, PDF text, or a six-field manual form. Every rule still runs.
* **The user decides** — BillSahi drafts; it never sends. It is not legal advice, and says so in both
  languages in every complaint it produces.

## Honest limits

1. **Rupee figures are estimates.** They are computed from the dated tariff config, preferring the
   consumer's own printed rates. The config file itself lists what must be confirmed before filing.
2. **The tariff config must be kept current.** NEPRA notifies new schedules and quarterly adjustments.
   Replace the JSON file (and regenerate the embedded copy); never a number in code. The health
   endpoint and home screen warn when the configured period has expired.
3. **Reading a photograph is never perfect.** That is why low-confidence fields go back to the
   household, and why the manual form exists.
4. **The NEPRA agreement number is not yet independent validation** — see above.
5. **This is not legal advice** and does not create a lawyer–client relationship with anyone.

## Where it goes next

The Consumer Service Manual binds every distribution company, so moving beyond LESCO needs only a new
bill-layout adapter. Next: the actual CRC decision corpus, then SNGPL gas bills under OGRA (the same
slab problem), then WhatsApp and Urdu voice access — because the households that need this most are
the least likely to install an app.
