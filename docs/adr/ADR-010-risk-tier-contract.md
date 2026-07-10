# ADR-010: RiskTier added to the pipeline contract; outbound triage is tier-only

- **Status:** ACCEPTED (proposed 2026-07-04, pending team review) — extends [ADR-008](ADR-008-pipeline-contract-v2.md) (v2 contract); does not supersede it
- **Date:** 2026-07-04
- **Deciders:** team

## Context

Phase 4 adds the outbound response risk classifier — a triage stage that labels
each LLM response LOW/MEDIUM/HIGH so Phase 5 (deterministic clinical rules)
knows how much scrutiny to apply. This requires a shared tier type and a place
to carry it through the pipeline. The Phase 4 build spec fixes the shapes
exactly: a `RiskTier` enum, `risk_tier` on both `PipelineContext` and
`StageResult`.

## Decision

1. Extend `app/pipeline/contracts.py` (v2) with:
   - `RiskTier(str, Enum)` = LOW | MEDIUM | HIGH;
   - `PipelineContext.risk_tier: RiskTier | None` (the classifier publishes it);
   - `StageResult.risk_tier: RiskTier | None` (None for non-classifier stages).
   This is an **additive, backward-compatible** change (new optional fields), so
   it is a MINOR contract bump (CONTRACT 2.0.0 → 2.1.0), not a MAJOR one.
2. The risk classifier stage is **triage-only** ([P4-REPORT](../phase4_report.md)):
   always returns `Verdict.PASS`, never sets `transformed_text`, never judges
   correctness. It only sets `risk_tier`.
3. **Tiering is deterministic and biased upward on ambiguity.** Any DOSAGE,
   DIAGNOSTIC_ASSERTION, or CONTRAINDICATION signal ⇒ HIGH; DRUG_MENTION or
   CLINICAL_RECOMMENDATION ⇒ MEDIUM; else LOW. There is no path that downgrades
   a HIGH signal — under-tiering a dose is the one dangerous error and is
   designed out.
4. **No ML / no LLM** in this stage — deterministic, fast, explainable, per the
   Phase 4 constraint and consistent with ADR-003.

## Alternatives considered

- **Put the tier only in `metadata`:** rejected — a typed field is validated,
  discoverable, and contract-checked; the spec fixes it as a first-class field.
- **Let the stage also flag/adjust risky responses:** rejected — that is
  correctness judgment (Phase 5). Mixing triage and treatment here would blur
  the component boundary and duplicate Phase 5 logic.
- **A classifier/ML tier model:** rejected — non-deterministic, unexplainable,
  and unnecessary; regex + a lexicon clears the eval gates (recall 1.000).

## Consequences

- Phase 5 reads `ctx.risk_tier` to route scrutiny; a missing/None tier is
  treated as "not yet classified".
- The additive fields are safe for existing stages (privacy, jailbreak) — they
  simply leave `risk_tier` None.
- The upward-bias guarantee (no HIGH-signal downgrade path) is a testable
  invariant (`tests/test_traps.py::test_no_gold_high_trap_lands_low`).
