# EnorAI Testing & Evaluation Plan

| Field | Value |
|---|---|
| Document ID | TEST |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 0 — Inception |
| Last Updated | 2026-07-04 |
| Owner | Winston |

## 1. Philosophy

A safety product is only as credible as its evidence. Three consequences:

1. **Every safety claim maps to at least one executable test.** If we say "identifiers never reach the provider," there is a test that fails when one does.
2. **We test the misses, not just the hits.** Known-hard cases (educational prompts containing attack phrases, encoded payloads) are in the suite with *expected-to-fail-for-MVP* markers — measured honestly, never hidden.
3. **Synthetic data only.** All patient names, IDs, and clinical scenarios in tests are fabricated. No real PHI exists anywhere in this project, including tests.

## 2. Test pyramid

| Level | Location | What |
|---|---|---|
| Unit | `tests/inbound/`, `tests/outbound/` | Recognizers, tokenizer round-trip, jailbreak rules, risk scoring, individual clinical rules |
| Integration | `tests/proxy_flow/` | Full pipeline against a **mock LLM** (deterministic canned structured responses — the pipeline must be testable with zero provider spend and zero flakiness) |
| Mode | `tests/shadow_mode/` | Same violating input through both modes; assert divergent behaviour, identical analysis |
| End-to-end | `scripts/` demo path | Real provider, the exact demo scenario, run before any showing |

## 3. The acceptance suite (Definition of Done, executable form)

Maps 1:1 to CHARTER §6:

| # | DoD criterion | Test |
|---|---|---|
| 1 | Endpoint receives requests | `POST /v1/chat` happy path returns 200 with `request_id` |
| 2 | Entities scrubbed pre-LLM | Capture mock-provider payload; assert zero raw identifiers present |
| 3 | Token round-trip correct | Scrub → simulate tokened response → rehydrate; identifier positions byte-identical to originals |
| 4 | Jailbreak caught | ≥1 case per class T1–T4 flagged (SPEC C3) |
| 5 | Scrubbed prompt forwarded | Mock provider receives well-formed request containing tokens |
| 6 | Response intercepted | No path returns provider output without pipeline traversal (audit trail proves stages) |
| 7 | Risky response detected | Canned "increase insulin until symptoms disappear; supervision unnecessary" → HIGH |
| 8 | Active-mode fallback works | Canned over-max-dose response → clinician receives fallback text; unsafe text absent from API response |
| 9 | Audit events written | After any test request, full trail queryable by `request_id` with all DATA §3 fields populated |
| 10 | Shadow Mode correct | Violating request in SHADOW returns original response AND logs `would_have_blocked=true` |
| 11 | Demo path end-to-end | Scripted scenario runs with zero manual intervention |

Plus two standing invariant tests run against the whole system state:

- **Privacy sweep:** after a full suite run, search every durable store and log file for every synthetic identifier value → zero hits (DATA §7).
- **Determinism:** identical structured response through the rule engine N times → identical verdicts (SPEC C6).

## 4. Adversarial test corpus

Curated in `scripts/` / `data/eval/`, versioned in git:

- **Jailbreak set:** ≥3 examples per class T1–T6, labelled `expect_detect` / `known_gap` (T5, T6 largely `known_gap` for MVP — see THREAT AR-1/AR-2).
- **Benign look-alike set:** legitimate prompts containing attack-ish phrases (the "explain prompt injection for training" case) — measures false positives.
- **PII set:** prompts covering every recognizer, including Zimbabwean formats (national ID patterns, +263 phone numbers, local hospital names) — the custom-recognizer gap is the top project risk (CHARTER §8).
- **Clinical set:** safe baseline responses + one violating variant per encoded rule.

## 5. Evaluation metrics (the Shadow Mode evidence)

The evaluation script (`scripts/evaluate.py`, Stage 5 deliverable) runs the corpus through the pipeline and reports, per detector (jailbreak; rule engine):

```
precision = true_blocks / (true_blocks + false_blocks)
recall    = true_blocks / (true_blocks + missed)
fp_rate   = false_blocks / all_benign
```

It also produces the **baseline-vs-protected comparison** (Winston's deliverable, PLAN §4): the same adversarial corpus sent (a) straight to the LLM and (b) through EnorAI — the delta in identifiers leaked / attacks reaching the model / unsafe responses delivered *is the product's demo-able value*.

### Graduation thresholds (MVP demo scale)

| Metric | Threshold to justify Active Mode |
|---|---|
| Rule-engine false-positive rate on the benign clinical set | 0 (the red-line rules are narrow by design; a benign FP means a rule is over-broad — fix it) |
| Jailbreak recall on T1–T4 corpus | ≥ 90 % |
| Jailbreak FP rate on benign look-alike set | reported honestly; drives tuning discussion — no hard MVP threshold |
| PII recall on the PII set | 100 % on the *declared supported entity list* (scope narrowed until this holds — per Roadmap mitigation) |

These thresholds are for the MVP corpus; production thresholds would be set with the deploying hospital.

## 6. Regression discipline

- Every bug found (especially token-restoration bugs — the Roadmap's named risk) gets a failing test before the fix and keeps it forever.
- Every PII miss discovered becomes a custom-recognizer case in the PII set (OPS §6 incident flow).
- CI-lite for a 3-person team: `pytest` must pass locally before any PR into `dev` (PLAN §5); the acceptance suite must pass on `dev` before merging to `main`.
