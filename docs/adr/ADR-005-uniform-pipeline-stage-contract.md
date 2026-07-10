# ADR-005: All guards implement one uniform pipeline stage contract

- **Status:** ACCEPTED (proposed 2026-07-04, pending team review)
- **Date:** 2026-07-04
- **Deciders:** team

## Context

Four guard components (privacy C2, jailbreak C3, risk C5, clinical rules C6) will be built by different people in the same week and must compose into one pipeline. Without a shared interface, each component invents its own inputs/outputs, integration becomes N×N adapter work at the deadline ("modules work separately but fail together" — the named project-killing risk), and Shadow Mode requires per-component `if mode:` logic scattered through the codebase.

There is also an audit requirement: every stage decision must be recorded uniformly (same fields, same timing methodology) or the dashboard and evaluation metrics become apples-to-oranges.

## Decision

One contract, defined **before any component code** (`app/core/contracts.py`, spec in [docs/10-pipeline-stage-contract.md](../10-pipeline-stage-contract.md)):

1. Every guard is a `PipelineStage` subclass implementing exactly `evaluate(PipelineContext) → StageOutcome` (verdict `pass|flag|block`, optional transformed text, reasons, details). The base class — not stage authors — owns timing and result assembly.
2. `PipelineContext` is the single mutable state threaded through a request; `StageResult` is the frozen per-decision record, mapping 1:1 to an `AuditEvent`.
3. **Stages never enforce.** The `PipelineRunner` is the single enforcement point: `BLOCK` halts in ACTIVE, is recorded-and-continued in SHADOW. Text transformations apply in both modes (privacy is not enforcement-optional).
4. The contract is locked at acceptance; changes require a superseding ADR + MAJOR CONTRACT-doc bump.

## Alternatives considered

- **Each component defines its own interface, orchestrator adapts:** rejected — adapter sprawl, integration risk lands at the deadline, no uniform audit record.
- **Middleware-chain pattern (each stage calls the next):** rejected — enforcement and ordering decisions get buried inside stages; Shadow Mode would need cooperation from every stage instead of one runner.
- **Verdict-rich vocabulary (sanitize/warn/escalate/...):** rejected for MVP — three verdicts cover the roadmap's actions; `flag` + `details` absorbs nuance; a richer vocabulary can supersede later without touching stage internals.

## Consequences

- Tinavo, Tanatswa, and Winston build in parallel against one socket; integration is composition, not negotiation.
- Shadow/Active is one decision point in the runner (ADR-004's requirement falls out for free).
- Component 7 becomes an INSERT: every stage emits the same `AuditEvent` shape.
- Cost: guards must express themselves through verdict+reasons even when awkward; the escape hatch is `details{}`, and the registry in CONTRACT §4 keeps stage names disciplined.
