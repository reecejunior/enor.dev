# EnorAI Pipeline Stage Contract

| Field | Value |
|---|---|
| Document ID | CONTRACT |
| Version | 2.1.0 |
| Status | ACTIVE — **LOCKED** (changes = MAJOR bump + superseding ADR + all-team review) |
| Stage | 4 — Outbound Safety |
| Last Updated | 2026-07-04 |
| Owner | Tanatswa |
| Implementation | **v2 (guard stages): `app/pipeline/contracts.py`** · v1 (runner/audit mapping only): `app/core/contracts.py` |

> **v2.0.0 ([ADR-008](adr/ADR-008-pipeline-contract-v2.md)):** guard stages are
> now **async** (`async def run(ctx) -> StageResult`) against
> `app/pipeline/contracts.py` — `PipelineContext(request_id, tenant_id, mode,
> inbound_text, outbound_text, metadata)`, `StageResult(stage_name, verdict,
> transformed_text, reasons, detections, latency_ms)`, Mode values lowercase.
> All principles below (single enforcement point, transformations in both
> modes, no raw values in reasons/details) carry over unchanged. The v1 shapes
> documented in the body remain authoritative only for the Phase 1 runner and
> audit-event mapping until Phase 3 consolidation.

> **v2.1.0 ([ADR-010](adr/ADR-010-risk-tier-contract.md), additive/MINOR):**
> added `RiskTier` (low|medium|high) plus optional `risk_tier` fields on
> `PipelineContext` (published by the Phase 4 risk classifier) and `StageResult`
> (None for other stages). The outbound risk classifier is **triage-only** —
> always `Verdict.PASS`, never transforms, never judges correctness — and biases
> upward on ambiguity (no HIGH-signal downgrade path).

This is the Phase 0 contract that lets three people build guards in parallel without stepping on each other. Every guard — privacy (C2), jailbreak (C3), risk (C5), clinical rules (C6) — plugs into this one socket. Decided in [ADR-005](adr/ADR-005-uniform-pipeline-stage-contract.md).

## 1. The shape in one picture

```
                 PipelineContext (mutable, one per request)
                 ┌────────────────────────────────────────┐
 stage 1 ──run──►│ request_id · mode · text · patient_ctx │──► StageResult 1 ─► observer (audit)
 stage 2 ──run──►│ structured_response · entity_types     │──► StageResult 2 ─► observer (audit)
 stage 3 ──run──►│ token_map_keys · metadata · results[]  │──► StageResult 3 ─► observer (audit)
                 └────────────────────────────────────────┘
                          PipelineRunner = the ONLY enforcement point
                          BLOCK + ACTIVE → halt · BLOCK + SHADOW → record & continue
```

## 2. Types (normative)

Defined in `app/core/contracts.py`; summarized here — the code and this table must never disagree.

| Type | Role | Key fields |
|---|---|---|
| `Mode` | Enforcement regime | `SHADOW` \| `ACTIVE` |
| `Direction` | Which leg a stage guards | `inbound` \| `outbound` |
| `Verdict` | The only 3 things a guard may say | `pass` \| `flag` \| `block` |
| `StageOutcome` | What `evaluate()` returns | `verdict`, `transformed_text?`, `reasons[]`, `details{}` |
| `StageResult` | **Frozen** record of one decision | outcome fields + `stage`, `direction`, `latency_ms`, `timestamp` (UTC) |
| `PipelineContext` | Mutable per-request state | `request_id`, `mode`, `client_id`, `text`, `patient_context`, `structured_response?`, `detected_entity_types[]`, `token_map_keys[]`, `metadata{}`, `results[]` |
| `PipelineStage` (ABC) | What every guard subclasses | classvars `name`, `direction`; implements `evaluate(ctx) → StageOutcome` |
| `PipelineRunner` | The single enforcement point | `run(ctx) → PipelineHalt`; takes `observers` for audit |

## 3. Rules stage authors must follow

1. **Implement `evaluate()` only. Never override `run()`.** The base class owns timing, timestamping, result assembly, and context accumulation — uniformly, so latency numbers are comparable across stages.
2. **Never enforce inside a stage.** Return `BLOCK`; the runner decides what that means under the current mode. A stage that raises, refuses, or mutates flow control has broken Shadow Mode.
3. **Transformations apply in both modes.** `transformed_text` (e.g., tokenization) updates `ctx.text` in SHADOW and ACTIVE alike — privacy is not enforcement-optional. Only verdict *enforcement* is mode-gated.
4. **`reasons` and `details` are audit-bound: no raw PII/PHI, ever.** Rule IDs (`R-017`), pattern names (`T1:instruction_override`), entity *types* (`["PERSON"]`) — never values. (DATA §7.)
5. **`verdict` semantics:** `pass` = no objection · `flag` = noteworthy, recorded, never halts · `block` = violation, enforced only by the runner in ACTIVE.
6. **Stage `name` is a stable identifier** — it appears in every audit event and dashboard filter. Registry below; adding a stage adds a row here (MINOR bump).

## 4. Stage name registry

| `name` | Direction | Component | Owner |
|---|---|---|---|
| `pii_tokenization` | inbound | C2 | Winston |
| `jailbreak_detection` | inbound | C3 | Winston |
| `risk_classification` | outbound | C5 | Winston |
| `clinical_rules` | outbound | C6 | Winston |
| `pii_echo_scan` | outbound | C2 (reuse, TH-14) | Winston |

(The LLM call (C4) and token rehydration are pipeline *steps* but not guard stages — they sit between the inbound and outbound runners in the orchestrator, which Tanatswa owns.)

## 5. Runner semantics (Component 8 in four lines)

```
for stage in stages:
    result = stage.run(ctx)          # timed, appended to ctx.results
    notify_observers(ctx, result)    # audit insert happens here — including for halting blocks
    if result.verdict == BLOCK and ctx.mode == ACTIVE:
        halt                         # caller substitutes refusal/fallback
```

- SHADOW: nothing halts, nothing is altered by verdicts; `BLOCK` becomes `would_have_blocked` evidence.
- Observers are notified for **every** result including the halting one — the audit trail must contain the blocking decision itself.
- Enforcement lives here and **nowhere else**. Any `if mode == ...` outside the runner (and the caller's fallback substitution) is a contract violation — that is how shadow measurements stop predicting active behaviour (ADR-004 §Decision 1).

## 6. Audit emission

Every `StageResult` maps 1:1 to an `AuditEvent` (`app/audit/events.py`) via `AuditEvent.from_stage_result(ctx, result)` — the only sanctioned constructor. Schema and storage: [DATA §3a](05-data-and-logging-schema.md). This is why Component 7 is an INSERT statement.

## 7. Change policy

This contract is **LOCKED** as of 2026-07-04 (Stage 1). Amending any normative shape in §2–§6:

1. Write a superseding ADR; all three members review.
2. MAJOR bump of this document; update `app/core/contracts.py` and `tests/test_contracts.py` in the same PR.
3. CHANGELOG entry.

The tests in `tests/test_contracts.py` are the executable form of this contract — if new code requires changing those tests, you are amending the contract; follow the procedure.
