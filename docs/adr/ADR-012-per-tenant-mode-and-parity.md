# ADR-012: Per-tenant mode; parity is the product guarantee (single enforcement point)

- **Status:** ACCEPTED (proposed 2026-07-05, pending team review) — realises ADR-004 (shadow-first) as a proven, per-tenant guarantee
- **Date:** 2026-07-05
- **Deciders:** team

## Context

EnorAI's adoption pitch is "deploy in SHADOW, we'll show you what we would have
blocked, then flip to ACTIVE." That is only honest if SHADOW and ACTIVE run the
identical decision logic and differ solely in application. Mode is currently a
single global setting; hospitals need per-tenant mode, and the parity claim
needs to be *proven*, not asserted.

## Decision

1. **Mode is per-tenant, default SHADOW.** `app/config/tenant_mode.py` resolves
   `tenant_id → Mode`; a missing row / unparseable value / any resolution error
   resolves SHADOW. A fresh deployment blocks no one by accident. Flipping to
   ACTIVE requires a non-empty actor + explicit acknowledgement and writes an
   audited `mode_change` event.
2. **Exactly one mode-dependent decision-application point:**
   `app/rules/enforcement.py::enforce()`. Every upstream guard stage is
   mode-blind — it may *record* `mode` in its audit event but must not branch on
   it. Enforced by a machine-checked source scan
   (`tests/test_enforcement_single_point.py`) plus a runtime decision-field
   identity assertion.
3. **The parity invariant is a tested guarantee, not a claim.** A golden corpus
   (all verdict types) and a randomized divergence hunt (≥200 pairs) run the full
   pipeline in both modes and assert decision fields are byte-identical, with the
   only differences being `transformed_text` and the applied/`would_have_*`
   fields. The enforcement point emits `would_have_blocked` / `would_have_softened`
   / `applied` so a SHADOW report predicts ACTIVE behaviour.
4. **Honest bound:** parity is proven over tested inputs, not formally verified
   for all inputs; a green divergence hunt is evidence, not certainty. Stated in
   the report.

## Alternatives considered

- **Assert parity in docs without a falsification test:** rejected — the whole
  value is the *evidence*; an untested parity claim is exactly the silent
  falsehood this phase exists to prevent.
- **Duplicate SHADOW/ACTIVE code paths for clarity:** rejected — divergence
  becomes inevitable; one mode-blind path + one enforcement branch is the only
  design that keeps shadow evidence valid.
- **Default ACTIVE for configured production tenants:** rejected — default must
  be SHADOW everywhere; ACTIVE is always an explicit, audited, acknowledged act.

## Consequences

- Hospitals get a per-tenant, zero-risk on-ramp and a decision-fact shadow report
  that genuinely predicts enforcement.
- Any future stage MUST be mode-blind or the single-point test fails — a durable
  guardrail on the product's core promise.
- The legacy v1 `PipelineRunner` mode branch and the gateway audit-write
  fail-safe are documented sanctioned exceptions, reconciled in the runner
  consolidation.
