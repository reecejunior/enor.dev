# ADR-004: Every deployment starts in Shadow Mode; Active Mode is earned with evidence

- **Status:** ACCEPTED (proposed 2026-07-04, pending team review)
- **Date:** 2026-07-04
- **Deciders:** team

## Context

A freshly deployed rule set has unknown precision. If EnorAI launches enforcing and blocks a significant share of *correct* clinical responses (e.g., 35 false blocks per 90 safe answers), clinicians will abandon it within days, and no amount of later tuning restores that trust. Conversely, hospitals will not adopt a system whose first act is to interrupt their doctors. High-stakes industries (aviation, finance, healthcare) introduce such systems the same way: **observe first, enforce later.**

## Decision

1. The pipeline is built **once**, mode-agnostic; Shadow vs Active differs at exactly one enforcement decision point (SPEC C8). No per-mode logic forks anywhere else — otherwise shadow measurements stop predicting active behaviour.
2. The default mode in configuration is **SHADOW**. Enforcement is always an explicit, audited act (`mode_switch` event).
3. Shadow Mode is implemented **before** enforcement in the build order (Stage 5 gates on it).
4. Switching to Active follows the graduation procedure (OPS §4): observe → human-label `would_have_blocked` events → compute precision/recall/FP-rate (TEST §5) → tune → switch only when thresholds clear.
5. Reverting Active → Shadow is always available and carries no process penalty; it is a designed control, not a failure.

## Alternatives considered

- **Launch in Active Mode ("it's tested"):** rejected — lab tests can't measure false-positive rate against real clinical traffic; the cost of being wrong is unrecoverable trust loss.
- **Per-rule shadow flags instead of a global mode:** attractive later (gradual per-rule graduation); rejected for MVP as scope — the global switch delivers the deployment story in one config value.

## Consequences

- Hospitals get a zero-risk adoption path — the single strongest answer to "why would a hospital let you block clinical advice?"
- We must build the measurement loop (labelling via dashboard, evaluation script) as first-class deliverables, not afterthoughts — they are the graduation mechanism.
- Every audit event must record the mode it was made under (DATA §3), or shadow-era data can be mistaken for enforcement-era data in later analysis.
