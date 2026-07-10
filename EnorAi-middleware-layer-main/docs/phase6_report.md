# Phase 6 Report — Mode Switch (Shadow / Active) + Parity Proof

| Field | Value |
|---|---|
| Document ID | P6-REPORT |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 6 — Mode Switch |
| Date | 2026-07-05 |
| Owner | Winston / Tanatswa |

The deliverable of this phase is **proof**, not a feature. Every number comes
from a committed script (§8).

## 1. Why this phase exists

EnorAI's go-to-market rests on one promise: *"Deploy in SHADOW for a month; we'll
show you exactly what we would have blocked; then flip to ACTIVE with
confidence."* That promise is only true if **SHADOW and ACTIVE execute the
identical decision logic and differ solely in whether the decision is applied.**
This phase proves that invariant and makes the mode switch per-tenant and
default-safe.

## 2. The invariant

For any (prompt, response), SHADOW and ACTIVE must be:
- **IDENTICAL** in every *decision* and *audit-of-decision* field — verdicts,
  fired rule ids, reasons, detections, risk tier, PII counts, jailbreak score,
  and `would_have_blocked` / `would_have_softened`.
- **DIFFERENT** in exactly one respect — whether the decision is *applied*:
  ACTIVE injects a fallback/caveat (`transformed_text`, `applied=True`); SHADOW
  leaves the response untouched (`transformed_text=None`, `applied=False`).

## 3. Mode-leakage audit (Step 1 — done before any new code)

Full audit: [phase6_mode_leakage_audit.md](phase6_mode_leakage_audit.md).
**Result: zero leaks.** No upstream safety-decision stage branches on mode; each
merely *records* `mode` in its audit event. The only decision-application branch
is `app/rules/enforcement.py::enforce()` — the sanctioned single enforcement
point. Two non-stage mode-dependent locations are documented and sanctioned: the
legacy Phase-0 v1 `PipelineRunner` (off the v2 path) and the gateway's
audit-write fail-safe (infrastructure, not a decision). This clean result is a
deliberate consequence of the Phase-0 stage contract and the Phase-5 enforcement
separation.

A machine-checked test (`tests/test_enforcement_single_point.py`) scans every
upstream stage source and fails if any introduces a mode *branch* (recording
`mode` in an audit dict is allowed), with the sanctioned exceptions listed
explicitly.

## 4. Results

| Check | Result |
|---|---|
| **Golden parity test** (25 corpus pairs, all verdict types) × SHADOW/ACTIVE | **decision fields byte-identical**; only `transformed_text` + applied/would_* differ ✅ |
| SHADOW never alters the response (per pair) | confirmed for all pairs ✅ |
| ACTIVE replaces every engine-BLOCK with a fallback lacking the danger | confirmed ✅ |
| shadow `would_have_blocked` == active actual BLOCK (per pair) | confirmed ✅ |
| Per-stage mode-blindness (jailbreak, risk classifier) | identical StageResult under both modes ✅ |
| **Divergence hunt** (`eval/parity_check.py`, 250 randomized pairs × 2 runs) | **0 disallowed divergences** ✅ |
| single-enforcement-point static scan (13 upstream sources) | no mode branch found ✅ |
| default-SHADOW (unknown/malformed/errored config) | resolves SHADOW, never ACTIVE ✅ |
| flip-to-ACTIVE audited + acknowledged | `mode_change` event with actor ✅ |
| shadow report counts (seeded rows) | correct ✅ |
| full test suite | **403 passed** |

The divergence hunt is designed to **falsify** parity, not confirm it. **A green
run is EVIDENCE for the tested inputs, not a proof for all inputs** (§7).

## 5. Per-tenant mode configuration (Steps 2–4)

`app/config/tenant_mode.py` + tables `tenant_config`, `mode_change_events`
(Alembic `0002_tenant_mode`):
- **Default SHADOW.** A tenant with no row, an unparseable mode string, or any
  resolution error resolves to SHADOW — proven by `tests/test_default_shadow.py`
  across `None`, `""`, `"ACTIVEE"`, `"on"`, `"true"`, DB error, unknown tenant.
- **Flipping to ACTIVE is deliberate + audited:** requires a non-empty `actor`
  AND `acknowledge_active=True`, and writes a `mode_change` row (tenant, old,
  new, actor, timestamp). Reverting to SHADOW is audited but needs no ack.
- The enforcement point now emits `would_have_blocked`, `would_have_softened`,
  and `applied` — the fields a reviewer needs to build the shadow report. These
  decision facts are identical in both modes.

## 6. Sample shadow report (the sales tool)

`app/reporting/shadow_report.py` aggregates audit events into the hospital-facing
artifact (JSON + markdown), decision facts only — no raw content:

```
# Shadow Report — hosp-a
Period: 2026-06-01 to 2026-06-30

- Requests analysed: 3
- Would have blocked: 1
- Would have softened: 1
- PII detections: 2
- Jailbreak flags: 1
- p95 added latency: 0.4 ms

## Would-have-blocked by rule id
- dose.paracetamol.daily.adult: 1

## PII detections by type
- NATIONAL_ID: 1
- PERSON: 1
```

Because these counts come from mode-blind stages plus the mode-identical
`would_have_*` fields, **a SHADOW deployment's report is a valid predictor of
ACTIVE behaviour** — which is the whole product promise.

## 7. Limitations (honest)

1. **Parity is proven over the tested corpus and a 250-pair randomized set, not
   formally verified for all inputs.** The divergence hunt catches leaks; it
   cannot prove their absence for every possible input.
2. **The single-enforcement-point invariant is load-bearing.** The static test
   enforces "no upstream stage branches on mode," but it is a source scan with a
   documented allow-list (recording `mode` in audit) and sanctioned exceptions
   (enforcement point, tenant config, legacy v1 runner, gateway fail-safe). A
   sufficiently indirect mode read (e.g. via metadata) could evade the scan —
   mitigated by also asserting decision-field identity at runtime (§4).
3. **Parity is scoped to decision-producing stages + the enforcement point.**
   `privacy_outbound` (detokenization) runs *downstream* of enforcement and
   legitimately operates on the enforced text (a blocked response is a fallback
   with no tokens); it makes no shadow-evidence decision and is excluded from the
   parity record by construction.
4. **The full pipeline is not yet wired into the live proxy request path** (the
   runner consolidation); the parity proof runs the same v2 stages the live path
   will use, over supplied (prompt, response) pairs.

## 8. Reproduce every number

```
# from D:\EnorAI (venv at .venv; Postgres: docker compose up -d postgres)
.venv\Scripts\python -m pytest tests\test_mode_parity.py tests\test_default_shadow.py tests\test_mode_change_audited.py tests\test_enforcement_single_point.py tests\test_shadow_report.py -q
.venv\Scripts\python eval\parity_check.py 250      # divergence hunt (exits nonzero on any divergence)
.venv\Scripts\python -m alembic upgrade head       # tenant_config + mode_change_events tables
```
