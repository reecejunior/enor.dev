# ADR-008: Pipeline contract v2 — async stages, tenant-aware context

- **Status:** ACCEPTED (proposed 2026-07-04, pending team review) — supersedes the stage/context/result shapes of [ADR-005](ADR-005-uniform-pipeline-stage-contract.md); the runner/enforcement principles of ADR-005 remain in force
- **Date:** 2026-07-04
- **Deciders:** team

## Context

Phase 2 fixed the guard-stage interface as part of its build specification:
stages are **async callables** (`async def run(ctx) -> StageResult`), the
context carries a `tenant_id` and explicit `inbound_text`/`outbound_text`
fields, and `StageResult` gains a `detections` list (entity_type/start/end/
score — no values). The Phase 0 contract (`app/core/contracts.py`) was
synchronous and single-`text`; privacy stages do vault I/O (await) and CPU-bound
NER (thread offload), so async is not optional.

## Decision

1. The guard-stage contract is **`app/pipeline/contracts.py`**, verbatim as
   specified in the Phase 2 build order (Verdict pass/flag/block; Mode
   shadow/active lowercase; PipelineContext request_id/tenant_id/mode/
   inbound_text/outbound_text/metadata; StageResult stage_name/verdict/
   transformed_text/reasons/detections/latency_ms). It is contract-locked:
   changes require a superseding ADR.
2. ADR-005's **principles carry over unchanged**: stages never enforce; a
   single enforcement point acts on verdicts per mode; transformations apply
   in both modes; reasons/details never contain raw values.
3. `app/core/contracts.py` (v1) remains solely for the Phase 1 audit-event
   mapping and its tests; new guard stages implement v2 only. Consolidation
   (porting the runner + audit event onto v2) is scheduled with Phase 3
   (jailbreak stage), which needs the runner anyway.

## Alternatives considered

- **Adapt Phase 2 stages onto the v1 sync contract:** rejected — blocking the
  event loop on vault I/O/NER, and the build spec fixes the v2 interface
  explicitly ("do not improve the contract").
- **Migrate everything to v2 immediately:** rejected for scope — Phase 2's
  deliverables don't include the proxy wiring; a big-bang migration without
  the Phase 3 runner work would churn Phase 1 code twice.

## Consequences

- Two contract modules exist temporarily (v1: runner/audit mapping; v2: guard
  stages). The CONTRACT doc (v2.0.0) documents which is authoritative for what.
- Mode strings differ in case between v1 ("SHADOW") and v2 ("shadow"); the
  audit layer normalizes to uppercase at the row boundary
  (`stage_event_row_from_payload`).
