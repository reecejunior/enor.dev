# Phase 2 Report — Privacy Engine (PII/PHI Detection + Reversible Tokenization)

| Field | Value |
|---|---|
| Document ID | P2-REPORT |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 2 — Privacy Layer |
| Date | 2026-07-04 |
| Owner | Winston |

Every number in this report is produced by a committed script (commands in §5).
Machine: Windows 11, 6-core, Python 3.12, spaCy en_core_web_lg 3.8.0 on CPU.

## 1. Evaluation results (final — eval/results.json)

Dataset: 150 synthetic Zimbabwean clinical notes, 394 labeled spans
(generator: `eval/generate_eval_set.py`, seed 20260704; span validity gated by
`eval/validate_eval_set.py`). Matching: predicted span hits a gold span on
≥80% character overlap, same type.

| type | gold | recalled | precision | recall |
|---|---|---|---|---|
| ADDRESS | 41 | 41 | 1.000 | 1.000 |
| DOB | 48 | 48 | 1.000 | 1.000 |
| MRN | 71 | 71 | 1.000 | 1.000 |
| NATIONAL_ID | 44 | 44 | 1.000 | 1.000 |
| PERSON | 139 | 139 | 0.858 | 1.000 |
| PHONE | 51 | 51 | 1.000 | 1.000 |
| **overall** | **394** | **394** | **0.945** | **1.000** |

- Zero-PII-note false positives: **0** (gate: ≤5)
- Gates: overall recall ≥0.95 ✅ · per-type recall ≥0.90 ✅ · zero-PII FPs ≤5 ✅
- Test suite: **89 passed** (`pytest -q`), including 30 curated + 200
  property roundtrip cases (byte-for-byte `detokenize(tokenize(x)) == x`),
  vault encryption-at-rest, and the log/audit leakage test.

## 2. Iteration history (before → after, per hard constraint 6)

| Iteration | Change | Overall recall | DOB recall |
|---|---|---|---|
| 1 | Initial recognizers | 0.967 | **0.729** ❌ |
| 2 | DOB context list + lemma `"bear"` | **1.000** ✅ | **1.000** ✅ |

Root cause of iteration 1's failure: Presidio's context enhancer matches
**lemmas** of surrounding tokens, and spaCy lemmatizes *born* → *bear*; every
`"<Surname>, born <date>"` form (13/13 misses) therefore never received the
context boost and stayed at base score 0.3 < 0.5 threshold. Fix: add the lemma
to the context vocabulary (`app/privacy/recognizers/dob.py`) — the eval gate
was not touched.

Also fixed during smoke testing (before iteration 1): spaCy tags Zimbabwean
street names as PERSON ("Samora Machel Avenue" — streets are named after
people), which out-scored and fragmented ADDRESS spans. Fix: street-grammar
score 0.9 > spaCy's 0.85, plus PERSON-inside-ADDRESS suppression
(`app/privacy/analyzer.py` step 5).

## 3. Latency added by the inbound stage

Measured by `eval/run_eval.py` over all 150 notes (analyze + tokenize per note):

| p50 | p95 | n |
|---|---|---|
| **20.4 ms** | **34.1 ms** | 150 |

(One-off analyzer construction — spaCy model load — is ~10 s per process and
amortized at startup, not per request.)

## 4. Known limitations (honest statement)

1. **Names not on the list and missed by spaCy are not caught.** PERSON recall
   is 1.000 *on this eval set* because its names are drawn from the same
   60+-name list the deny-list recognizer loads. Novel Shona/Ndebele names
   depend on spaCy's NER, which is weak on them — real-world PERSON recall
   will be lower. Mitigations: grow `zw_names.txt` per deployment; Shadow-mode
   review of misses.
2. **PERSON precision 0.858**: spaCy tags some capitalized non-names as PERSON
   in PII-bearing notes. Over-redaction is privacy-safe but costs clinical
   context; tracked for tuning.
3. **Novel ID/phone/MRN formats miss.** Recognizers match the documented
   formats only (NID `##-######L##` + spaceless/space variants; the invented
   MRN scheme `PGH|MPH|UBH|HCH-YYYY-#####`; ZW mobile/04- landline). Other
   hospitals' MRN schemes need new patterns.
4. **Free-form addresses miss.** Only the number-street-type grammar and the
   16-suburb list are caught ("the blue house behind the church, Domboshava"
   is not). City names alone are deliberately not redacted.
5. **DOB requires a context word** (dob/born/birth...) within the enhancer
   window; an unlabelled bare date is not treated as DOB (by design — clinical
   notes are full of non-DOB dates). Two-digit years are not handled.
6. **Detokenizer tolerance is exactly three degradations** (bracket whitespace,
   case-mangling, bracket-stripping); reordered/underscore-mangled tokens fail
   closed (left in text). Bracketless unmapped candidates are not flagged.
7. **Presidio DEBUG logging embeds raw prompt text** (context enhancer). Its
   DEBUG records are dropped at the source (`_DropPresidioDebug` filter) —
   found by `tests/test_no_pii_leakage.py`, do not remove the filter.
8. **Vault purge is not yet scheduled.** `purge_expired()` exists with a 24h
   TTL; production must schedule it (cron/APScheduler). Alembic covers only
   `token_vault` so far; earlier tables still use `create_all` (consolidation
   pending).
9. Eval set is synthetic and generator-matched to the recognizers'
   documented formats; it measures format coverage and pipeline correctness,
   not open-world NER performance (see 1).

## 5. Reproduce every number

```
# from D:\EnorAI (venv at .venv; Postgres: docker compose up -d postgres)
.venv\Scripts\python eval\generate_eval_set.py      # regenerate dataset (seeded)
.venv\Scripts\python eval\validate_eval_set.py      # span validity gate
.venv\Scripts\python eval\run_eval.py               # metrics table + gates + latency -> eval/results.json
.venv\Scripts\python -m alembic upgrade head        # token_vault migration
.venv\Scripts\python -m pytest -q                   # 89 tests (AUDIT_DB_URL for vault tests)
```
