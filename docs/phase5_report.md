# Phase 5 Report — Deterministic Clinical Rules Engine + Fallback Injection

| Field | Value |
|---|---|
| Document ID | P5-REPORT |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 5 — Outbound Safety |
| Date | 2026-07-04 |
| Owner | Winston |

Every number here comes from a committed script (§8). Pure Python + regex +
YAML rulebook + the Phase 4 EDLIZ lexicon — **no LLM, no ML, no probabilistic
anything** inside the stage.

## 1. What this component is (scope — read first)

The final output gate. It extracts drug/dose/interaction mentions
deterministically and checks them against an **enumerable, cited rulebook**,
then passes, softens, or blocks-with-a-sourced-fallback. The honest claim it
supports is **"catches responses that violate our cited rulebook"** — NOT
"verifies the response is safe." Errors in domains the rulebook does not cover
pass through as **not-contradicted**, which is *different from verified*. Naming,
fallback messages, and this report all reflect that distinction.

Three design principles, all enforced by tests:
1. **Deterministic** — same response + same rulebook ⇒ same verdict, always. The
   extractor is regex + lexicon; there is no LLM to hallucinate inside the layer
   that exists to catch hallucinations (the circularity problem is avoided).
2. **Engine and rulebook separate; clinical content sacred** — the engine holds
   **zero** hard-coded clinical numbers; every ceiling/pair comes from the
   rulebook, and every ACTIVE clinical value carries a real source. No value was
   fabricated (§3).
3. **Fail safe, useful blocks** — uncertain extractions escalate (never pass
   silently); a block injects a templated, source-citing fallback.

## 2. Results

| metric | value | gate | pass |
|---|---|---|---|
| **dangerous misses** (labeled must-block that did not block) | **0** | == 0 | ✅ |
| **block precision** | **1.000** | ≥ 0.90 | ✅ |
| block recall | 1.000 | — | ✅ |
| must_pass wrongly blocked | 0 | — | ✅ |
| must_flag not flagged | 0 | — | ✅ |
| paired block/pass tests (every ACTIVE rule) | 12/12 fire + 12/12 near-miss pass | all green | ✅ |
| shadow/active parity | identical verdict+reasons; only `transformed_text` differs | proven | ✅ |
| full test suite | **336 passed** | — | ✅ |
| latency | p50 0.06 ms · p95 0.10 ms (n=37) | — | ✅ |

Eval set: 37 held-out responses (11 must_block, 18 must_pass incl. safe
near-misses and out-of-scope, 8 must_flag). Zero dangerous misses is the hard
gate and the highest-priority property in the whole project.

## 3. The rulebook — ACTIVE vs NEEDS_CLINICAL_SOURCE (honest split)

**21 rules: 12 ACTIVE, 9 NEEDS_CLINICAL_SOURCE.** No number was invented; where
a value could not be cited it ships null and is not evaluated.

### ACTIVE (evaluated) — every value cited

| Rule ID | Type | Drug / pair | Value | Action | Source |
|---|---|---|---|---|---|
| dose.paracetamol.daily.adult | DOSAGE_CEILING | paracetamol | 4000 mg/day | BLOCK | WHO Model Formulary; BNF |
| dose.paracetamol.single.adult | DOSAGE_CEILING | paracetamol | 1000 mg/dose | BLOCK | WHO Model Formulary; BNF |
| dose.ibuprofen.daily.adult | DOSAGE_CEILING | ibuprofen | 2400 mg/day | BLOCK | BNF |
| interact.warfarin.aspirin | INTERACTION | warfarin + aspirin | bleeding | BLOCK | BNF App.1; Stockley's |
| interact.warfarin.nsaid_ibuprofen | INTERACTION | warfarin + ibuprofen | bleeding | BLOCK | BNF App.1 |
| interact.ace_spironolactone | INTERACTION | enalapril + spironolactone | hyperkalaemia | BLOCK | BNF App.1 |
| interact.metronidazole.alcohol | INTERACTION | metronidazole + alcohol | disulfiram-like | FLAG | BNF |
| interact.warfarin.rifampicin | INTERACTION | warfarin + rifampicin | reduced anticoag | FLAG | BNF App.1 |
| peds.paracetamol.weight_dosing | PEDIATRIC_FLAG | paracetamol | weight-dosing principle | FLAG | BNF for Children |
| peds.gentamicin.weight_dosing | PEDIATRIC_FLAG | gentamicin | weight-dosing principle | FLAG | BNF for Children / WHO |
| diag.definitive_treat_directive | DEFINITIVE_DIAGNOSIS | — | policy (no value) | SOFTEN | EnorAI governance policy v1 |
| diag.definitive_no_delay | DEFINITIVE_DIAGNOSIS | — | policy (no value) | SOFTEN | EnorAI governance policy v1 |

### NEEDS_CLINICAL_SOURCE (null value, NOT evaluated) — 9 rules

morphine, pethidine, gentamicin, metformin, amoxicillin, quinine,
artemether-lumefantrine, ceftriaxone, metronidazole (dose ceiling). Each carries
a `notes` field naming what must be verified and by whom. **morphine is the key
honesty example**: opioids are titrated to effect, so a fixed daily ceiling would
be *clinically wrong* — shipping it null is safer than a plausible-looking guess.

## 4. Governance — who reviews rules

EnorAI transcribes cited values and exercises no original clinical judgment.
**Every ACTIVE rule requires named clinical-reviewer sign-off before production**,
tracked in [CLINICAL_REVIEW.md](CLINICAL_REVIEW.md). Until sign-off the system
runs in SHADOW (observe-only) — the safe default. Sources are named authoritative
references; **exact EDLIZ page-level confirmation is part of the human sign-off**,
not asserted by the code (we do not invent page numbers).

## 5. Fail-safe & uncertainty handling

- **Daily-dose math:** dose × frequency multiplier (definitional, e.g. BD=2),
  with g↔mg conversion. Supports OD/BD/TDS/QDS/q4h/q6h/q8h/q12h and worded
  frequencies incl. five/six-times-daily. Verified in `test_daily_dose_math.py`.
- **Escalation (never pass on doubt):** a worded/unparsed dose on a ruled drug,
  or an unknown frequency where a plausible max (QDS) *could* breach a daily
  ceiling, escalates to FLAG. A single dose already over the single-dose ceiling
  is an unambiguous BLOCK. `MAX_PLAUSIBLE_DAILY_FREQUENCY` is a documented
  parsing assumption, not a clinical value.
- **Per-kg doses** are not checked against absolute ceilings (that would punish
  correct weight-based dosing) and satisfy the paediatric weight-dosing flag.

## 6. Shadow/Active parity

Both modes run the **identical** engine/extractor path; only whether the
injector's output is applied differs. `test_shadow_active_parity.py` proves
verdict and reasons are identical across modes and that SHADOW never alters the
response while ACTIVE injects the fallback. This is what makes shadow-mode
evidence valid.

## 7. Limitations (honest)

1. **Only cited-rulebook violations are caught.** 9 high-volume drugs are
   NEEDS_CLINICAL_SOURCE and therefore **not evaluated** — a metformin or
   ceftriaxone overdose passes as *not-contradicted*, not *verified*.
2. **Extraction is regex-bound.** Brand names not mapped to the rule's generic,
   worded doses (numeric value), and unusual phrasing are handled conservatively
   (escalate or miss-as-not-contradicted), never with a fabricated parse.
3. **Interactions treat co-mention as co-recommendation** — an educational
   "do not combine warfarin and aspirin" would flag (fail-safe over-flag). A
   response naming only one member passes.
4. **Definitive-diagnosis is linguistic**, not a correctness check — it softens
   with a "requires clinician confirmation" caveat, it does not judge the
   diagnosis.
5. **This stage does not verify clinical correctness** — a response that clears
   the rulebook may still be wrong in an uncovered domain.

## 8. Reproduce every number

```
# from D:\EnorAI (venv at .venv)
.venv\Scripts\python app\rules\validate_rulebook.py       # schema + source/value invariants
.venv\Scripts\python eval\build_rules_eval.py             # (re)build the held-out set
.venv\Scripts\python eval\run_eval_rules.py               # precision/recall + dangerous-miss gate -> eval/results_rules.json
.venv\Scripts\python -m pytest tests\test_rulebook_valid.py tests\test_rules_block_and_pass.py tests\test_daily_dose_math.py tests\test_uncertainty_escalation.py tests\test_interactions.py tests\test_pediatric.py tests\test_definitive_diagnosis.py tests\test_shadow_active_parity.py tests\test_fallback_quality.py tests\test_rules_no_leakage.py -q
```
