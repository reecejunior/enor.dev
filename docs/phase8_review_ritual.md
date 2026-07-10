# Phase 8 — The Weekly Shadow-Log Review Ritual (runbook)

| Field | Value |
|---|---|
| Document ID | P8-REVIEW-RITUAL |
| Status | ACTIVE |
| Stage | 8 — Hardening |
| Cadence | Weekly (suggested: Friday, 30 min) |
| Owner | The three-person team (Tinavo, Tanatswa, Winston) |

The shadow-log review loop **is the product**: it is how shadow data becomes a
better, trusted rulebook. This is a repeatable 30-minute ritual, not a chore.

## Who runs it

One rotating **facilitator** each week (rotate across the three). A **clinical
reviewer** is on call for any proposed change to a clinical value.

## Inputs (generated, not hand-collected)

```
# per tenant, for last week:
.venv\Scripts\python -c "from app.review.weekly_report import build_weekly_pack, active_rule_ids_from_book; ..."
```
The pack (`app/review/weekly_report.py`) produces the counts, hot/dead rules,
false-positive candidates, and the p95 latency trend as JSON + markdown.

## What to look at, in order (the discipline)

1. **Dangerous misses first.** Any gold-known unsafe response that passed? (From
   the eval suites + any incident reports.) A dangerous miss is the highest
   priority in the whole project — fix before anything else.
2. **False-positive rate.** Walk the pack's *false-positive candidates* and *hot
   rules*. For each hot rule, sanity-check a sample of the requests it blocked:
   were they genuine violations, or is the rule over-firing on legitimate
   clinical questions? (Remember Phase 3/4: blocking a clinician is worse than a
   miss.)
3. **Dead rules.** Rules that never fired this week — are they mis-scoped, or is
   the traffic just not hitting them? Note, don't reflexively delete.
4. **Latency.** Is p95 within the [budget](phase8_latency_budget.md)? Any day
   spiking? (Usually a load/scaling signal, not a rule signal.)

## How a change flows (closing the loop)

1. The reviewer proposes a change (raise a threshold, add an exception, retire a
   dead rule, or fix a ceiling).
2. **If it touches a clinical value** (a dose ceiling, an interaction), it goes to
   the **Phase 5 clinical sign-off** (`docs/CLINICAL_REVIEW.md`) first — EnorAI
   never changes a clinical number without a named clinician.
3. The decision is recorded — append-only — in the **rule-tuning log**
   (`app/review/rule_tuning_log.py`): rule id, observation, action, who decided,
   and (for clinical changes) who signed off.
4. The change ships in SHADOW; **next week's pack measures whether it worked.**
   Shadow → review → change → measure. That is the loop.

## Sample pack (illustration)

```
# Weekly Review — hosp-a   (2026-06-29 to 2026-07-05)
- Requests analysed: 5 · Would have blocked: 3 · Would have softened: 1
- PII detections: 2 · Jailbreak flags: 1
## Hot rules
- dose.paracetamol.daily.adult: 2   ← sanity-check these blocks
## Dead rules
- dose.ibuprofen.daily.adult        ← never fired; mis-scoped or just no traffic?
## False-positive candidates
- dose.paracetamol.daily.adult — r1, r2
```

## The one rule of the ritual

**A rule change is only "done" when it is in the tuning log and, if clinical,
signed off.** No silent edits to the rulebook — the log is how the team (and any
auditor) sees why the rulebook is what it is.
