# BillSahi — how to pitch it

HackX 2026 · SPADES, LUMS · The Mickey Mouse Clubhouse

---

## The one thing to remember

> **AI reads the bill. Rules make the decision.**

Everything else in your pitch hangs off this sentence. It is your insight, your differentiator, and the
answer to every hard question. Say it at the start, say it during the demo, say it at the end.

You are not "an AI-powered app". You are **a rule engine that a household can trust, with an AI doing
the one job it is actually good at** — reading a blurry photo. Judges have seen forty AI-powered
projects. They have not seen one that deliberately keeps the AI out of the judgement and can explain
why.

---

## What judges at a hackathon actually reward

1. **Does it actually work?** — You win this outright. You have a working product.
2. **Is it technically hard?** — Deterministic rule engine, dated tariff config, auditable money, 178
   tests. You are not wrapping an API call in a text box.
3. **Does it matter to real people?** — Money back to households who can least afford the loss.
4. **Do you know its limits?** — Saying "this is reconstructed, not validated" makes judges trust
   everything else you said.

Most teams fail on 1 and 4. You are strong on both. So: **show it working, and be brutally honest
about what you haven't proved.** That combination is very hard to beat.

---

## The three-minute pitch, word for word

Rehearse until you are not reading. Timings matter — run it with a stopwatch.

### 0:00 — The problem, in one person's terms (20 seconds)

> "Rukhsana Bibi lives in Kot Lakhpat. She uses about forty-five units a month on a lifeline connection —
> the cheapest rate there is. Last month the meter reader came late, and her bill arrived at more than
> twice the correct rate. She has no way of knowing that. Every month, millions of households across
> Pakistan pay a bill they have no way to check."

*Why this works: a named person, a real number, and it takes twenty seconds. Do not say "Pakistan's
energy sector faces significant challenges."*

### 0:20 — Why it is worse than it sounds (20 seconds)

> "Electricity here is priced in slabs. So a bill isn't wrong by a few rupees — cross two hundred units by
> a single unit and a bill can jump from about two thousand to over eight thousand. One unit can cost a
> family a week's income."

### 0:40 — The gap (15 seconds)

> "The rules that protect these families already exist. NEPRA wrote them, published them, and enforces
> them when someone complains. Apps like Power Smart help you *send* a reading. Nobody checks the bill
> that comes back."

### 0:55 — The insight (15 seconds) ★ the most important fifteen seconds

> "So we built BillSahi. And we made one decision that shapes everything: **AI reads the bill, rules make
> the decision.** A language model is brilliant at reading a crumpled photo of a bill. It is not
> something a family should have to trust on whether they've been cheated. So the model only transcribes
> numbers. Every verdict comes from a named rule in NEPRA's own rulebook."

### 1:10 — The demo (60 seconds) ★ do not rush this, and do not talk over it silently

Turn to the screen. Do not narrate what you are about to click — just do it and speak in short sentences.

> "This is a real LESCO bill. Thirty-four days between readings, two hundred and twelve units."

*Tap. Verdict appears.*

> "Three rules broken. Six thousand seven hundred and thirty rupees. And here's the part we'd defend
> hardest —"

*Open "How was this worked out?"*

> "— every rupee is a line you can check against the bill in your hand. Thirteen hundred for the extra
> days. Nine hundred for the slab they pushed her into. Four and a half thousand for charging her in the
> wrong category. They add up exactly. We never count the same rupee twice."

### 2:10 — The honesty move (20 seconds) ★ this is what separates you

> "And here is a bill that is perfectly correct."

*Tap the clean sample.*

> "No violation. We say so plainly. A tool that can only find violations isn't a tool, it's an
> accusation."

### 2:30 — The action (20 seconds)

> "One tap turns that into a complaint in Urdu and English. It cites the clause. It sets out the
> evidence. It states the amount. It's ready for LESCO — and for NEPRA if LESCO doesn't fix it. We never
> send anything. That is always the household's choice."

*Show the Urdu letter for two full seconds. Let it speak.*

### 2:50 — Proof, and honest limits (20 seconds)

> "A hundred and seventy-eight automated tests. Twelve of NEPRA's own published findings, twelve agreements
> — and we'll tell you those twelve are reconstructed from their findings, not transcribed decisions, so
> what they prove is that the rules are implemented correctly. Collecting the actual decisions is
> tomorrow's work, and we'll report whatever number we get."

### 3:10 — Close (10 seconds)

> "The rules already exist. The families who need them will never read them. BillSahi reads the bill,
> applies the rule, and writes the complaint in the language they speak. Thank you."

**Then stop talking.** Do not add "so yeah". Silence is confident.

---

## If you only get sixty seconds

> "A single unit past two hundred can take a Lahore family's electricity bill from two thousand rupees to
> eight thousand. NEPRA's rules protect them — but they're written in English, in a rulebook no one
> reads. BillSahi reads your bill from a photo, checks it against NEPRA's own rules, shows the evidence
> and the rupees, and writes the complaint in Urdu. AI reads the bill. Rules make the decision."

Then immediately show the demo. Sixty seconds is enough *because* the product works.

---

## If you get five minutes, add these

* **The privacy answer** (30 sec) — "These are poor families' details. The bill is processed in memory
  and never stored. Name, address and reference number are masked in every report, and there's a test
  that fails the build if any of them leaks. No sign-up. No CNIC."
* **The technical depth** (30 sec) — "Every rate comes from a dated config file taken from NEPRA's
  notification, never hard-coded. Wherever the bill prints its own rates and taxes, we use the bill's
  numbers instead of ours. Corrections are applied in sequence so the amounts add up exactly — and
  there's a test for that."
* **The scale answer** (30 sec) — "The Consumer Service Manual binds every distribution company in
  Pakistan. A new city is a new bill-layout adapter. Gas under OGRA has the same slab problem. And the
  families who need this are on WhatsApp, not the App Store."

---

## The demo — choreography that won't fail you

1. **Before you present:** open the app, run the first sample bill once so the screen is warm, then go
   back to the start screen.
2. **Use a sample bill, not your own photo.** Wi-Fi and phone cameras fail on stage. The samples are
   generated from the same tariff config the engine uses — say so if asked.
3. **Have a screenshot of the verdict card open in a background tab.** If the demo dies, you switch to
   it and keep talking without pausing.
4. **Show the Urdu complaint.** It is the single most memorable thing you have. Judges will remember the
   Urdu on screen.
5. **Do not click through every check.** Three flags, one expanded calculation, the clean bill, the
   complaint. That's it.
6. **Say the rupee number out loud.** "Six thousand seven hundred and thirty rupees." Numbers spoken
   aloud land; numbers on a slide do not.

---

## The hard questions, and answers that hold up

**"Isn't this just ChatGPT reading a bill?"**
> "ChatGPT would give you an opinion you can't test and can't put in front of NEPRA. Our engine is
> deterministic — same bill, same verdict, same rupees, every time — and every flag names a clause.
> There are a hundred and seventy-eight tests. The AI does one job: transcription, with a confidence score
> on every field. Below seventy-five percent confidence, we don't issue a verdict — we ask the household
> to confirm."

**"How do you know your numbers are right?"**
> "We call them estimates, and the app says so on every screen. Three things make them defensible: the
> rates come from a dated config file taken from NEPRA's own notification, never from code; wherever
> the bill prints its own rates, adjustments and taxes, we use the bill's numbers instead of ours; and
> arrears and instalments are stripped from both sides so an old unpaid balance is never called an
> overcharge. Every line can be checked against the paper bill with a calculator."

**"Is this legal advice?"**
> "No. It reports a possible violation of a named rule and shows the evidence, and every complaint says
> in both languages that it isn't legal advice and alleges no fraud. Sending anything is entirely the
> household's decision."

**"LESCO will ignore it."**
> "Individually, maybe. But structured complaints that name a clause are what NEPRA's process is built
> to act on — and repeat complaints citing the same clause in the same subdivision are exactly what
> triggered NEPRA's excessive-billing inquiry in the first place."

**"What if the AI misreads the bill?"**
> "Then the rules would give a wrong answer, which is exactly why the model isn't trusted. Low-confidence
> fields go back to the household to confirm and the report is marked provisional until they do. And
> there's a manual form — six numbers off the bill — where every rule still runs with no AI at all."

**"How will you make money?"**
> "We haven't optimised for that this weekend, and I'd rather be honest than invent a business model.
> The obvious paths are consumer-rights organisations and legal aid, who file these complaints at scale,
> and the distribution companies' own regulators, who need the data. What we proved is that the checking
> can be done automatically and cheaply — well under one rupee per bill."

**"What's actually hard here?"**
> "Three things. Getting the money right — slab boundaries, protected status, proration, taxes, without
> double-counting; corrections are applied in sequence so the lines add up exactly. Knowing when *not* to
> flag — a household that lawfully used two hundred and thirty units is correctly billed un-protected, and
> we have a test that makes sure we never accuse them. And making it usable by someone who is elderly and
> can't read English."

---

## When you don't know the answer

Say this, exactly:

> "We haven't tested that yet — here's how we'd find out."

Then say how. Judges are not looking for omniscience; they are looking for whether you know the edge of
what you've proved. You have already built honesty into your product — build it into your answers.

---

## Mistakes that lose winnable hackathons

| Mistake | Do this instead |
|---|---|
| Reading from slides | Talk to the judges; the demo is your visual |
| Spending 3 of 5 minutes on the problem | 40 seconds on the problem, then the demo |
| "It uses AI and machine learning to leverage…" | Say what it does in plain words, then say why AI is kept away from the judgement |
| Overclaiming the 12/12 number | Volunteer the limitation before they find it. It converts a weakness into your strongest credibility |
| Demo that depends on live internet or a phone camera | Use the built-in sample bills |
| All four of you talking | One presenter, one demo driver, one on technical Q&A, one on impact — decide now |
| Running over time | Rehearse with a stopwatch and cut until you're 20 seconds under |

---

## Who does what

Decide this before you walk up. Suggested split, matching the roles in your proposal:

* **Speaker** — the three-minute script above. One voice, start to finish.
* **Demo driver** — knows the click path cold: sample 1 → check → how it's worked out → back → clean
  sample → back → complaint → Urdu. Practise it ten times.
* **Technical Q&A** — rule engine, tariff config, tests, the money maths.
* **Impact Q&A** — who it's for, privacy, scale, why it matters.

Whoever is not speaking stands where the judges can see them, looking at the judges — not at the screen.

---

## The night before

- [ ] Rehearse the full pitch **out loud, standing up, with a stopwatch** — three times minimum
- [ ] Run the demo on the actual laptop and the actual projector cable if you can
- [ ] `PYTHONPATH=backend python -m pytest backend/tests -q` → **178 passed**. Say this number once.
- [ ] Charge the laptop, bring the charger, bring a HDMI/USB-C adapter
- [ ] Screenshot of the verdict card saved to the desktop as backup
- [ ] Everyone can say the one line: *AI reads the bill. Rules make the decision.*

---

## The thirty-second version, for hallway conversations

> "We built BillSahi — you photograph your LESCO electricity bill and it checks it against NEPRA's own
> rules. It shows you exactly which rule was broken, shows the evidence, works out how many rupees you
> were overcharged, and writes the complaint in Urdu and English. AI reads the bill; the rules make the
> decision. It's working — want to see it?"

That last question is the whole trick. You have something that works. **Show it to people.**
