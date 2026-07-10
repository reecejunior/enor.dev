# ADR-011: Clinical rules engine is deterministic; rulebook is cited data; no fabricated values

- **Status:** ACCEPTED (proposed 2026-07-05, pending team review)
- **Date:** 2026-07-05
- **Deciders:** team

## Context

Phase 5 is the output gate that catches responses violating a clinical
rulebook and injects a safe fallback. It is the layer whose entire credibility
rests on not being able to hallucinate, and on never asserting a clinical
number that is not sourced. Three forces:

1. If we used an LLM to parse the response into structured claims, we would
   reintroduce a hallucination surface *inside the safety layer* — the
   circularity problem. The thing that catches model errors cannot itself be a
   probabilistic model.
2. Clinical values are sacred. A fabricated dose ceiling is worse than no rule,
   because it launders a wrong number as authoritative.
3. Uncertainty is unavoidable in regex extraction; resolving it by passing
   would let a dangerous dose through.

## Decision

1. **Fully deterministic** — extraction is pure regex + the Phase 4 EDLIZ
   lexicon (reused, not re-implemented, via `app.risk.signals` accessors); the
   engine is pure comparison. No LLM/ML anywhere in the stage.
2. **Rules are cited data, engine holds zero clinical numbers.** A Pydantic
   schema (`app/rules/schema.py`) enforces the invariant: a rule may be ACTIVE
   only with a non-empty `source` and non-null required values. Values that
   cannot be cited ship as `NEEDS_CLINICAL_SOURCE` (null) and are **not
   evaluated** — never fabricated. (v1: 12 ACTIVE, 9 NEEDS_CLINICAL_SOURCE.)
3. **Fail safe.** Uncertain extractions escalate to FLAG (or BLOCK when the
   parsed value is already an unambiguous violation); uncertainty is never
   resolved by passing. `MAX_PLAUSIBLE_DAILY_FREQUENCY` gates unknown-frequency
   escalation and is a documented parsing assumption, not a clinical value.
4. **Useful, sourced fallbacks.** A BLOCK replaces the dangerous response with a
   templated, source-citing message; a SOFTEN prepends a caveat and keeps the
   response. The fallback never copies the blocked dangerous text.
5. **Mode is the only enforcement difference.** SHADOW and ACTIVE run the
   identical engine/extractor path; only whether the injector's output is
   applied differs (ADR-004). Proven by a parity test.
6. **Governance:** EnorAI transcribes cited values, exercises no original
   clinical judgment, and every ACTIVE rule requires named clinical-reviewer
   sign-off before production (`docs/CLINICAL_REVIEW.md`). The honest product
   claim is "violates cited rulebook," never "verified safe."

## Alternatives considered

- **LLM-assisted claim extraction / LLM-judge verification:** rejected —
  reintroduces hallucination into the safety layer (the whole point of ADR-003
  and this component).
- **Fabricate plausible ceilings to maximize coverage:** rejected — explicitly
  prohibited; a wrong authoritative-looking number is more dangerous than an
  unevaluated one.
- **Hard-code common ceilings in the engine:** rejected — rules must be
  auditable data with per-value sources and reviewer sign-off, not code.

## Consequences

- Coverage is deliberately partial and honestly bounded: 9 high-volume drugs are
  unevaluated pending sourced values; their overdoses pass as *not-contradicted*.
  This is surfaced in naming, messages, and the report.
- The contract is unchanged (Phase 5 reuses existing StageResult fields:
  `transformed_text` for the fallback, `reasons`/`detections` for fired rules).
- Activating a NEEDS_CLINICAL_SOURCE rule is a governance action (supply +
  cite a value, reviewer sign-off), not a code change.
