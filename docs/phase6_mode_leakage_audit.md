# Phase 6 — Mode-Leakage Audit

| Field | Value |
|---|---|
| Document ID | P6-LEAKAGE-AUDIT |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 6 — Mode Switch |
| Date | 2026-07-05 |
| Method | `grep -n '\bmode\b|SHADOW|ACTIVE|Mode\.'` over all `app/**/*.py`, then read each hit |

## Purpose

Find every place code reads or branches on `mode` **before** writing any Phase 6
code. The parity guarantee is only true if the **only** thing that behaves
differently under SHADOW vs ACTIVE is the enforcement point applying (or
withholding) a decision. A single upstream stage that logs differently, skips a
check, or changes a verdict based on mode would silently invalidate every shadow
report. The audit below classifies each hit.

## Classification key

- **RECORD** — the code *records* `ctx.mode` into an audit field. Legitimate: it
  documents which regime a decision was made under; it does **not** change the
  decision. Required for shadow evidence.
- **ENFORCEMENT** — the one sanctioned place mode determines behaviour (applies
  vs withholds a decision). Legitimate by design.
- **CONFIG/API** — reads mode for configuration or the `/v1/mode` endpoint, not a
  safety-decision stage.
- **ENUM/DOC** — the `Mode` enum definition or a docstring/comment.
- **LEGACY** — a mode branch in the unused Phase-0 v1 runner (`app/core/contracts.py`),
  not on the live v2 stage path; to be reconciled in the runner consolidation.
- **LEAK** — an upstream safety-decision stage that branches on mode. **None found.**

## Findings — the decision stages (the part that matters)

| Stage (v2) | mode references | Branches on mode? | Verdict |
|---|---|---|---|
| `privacy_inbound.py` | `"mode": ctx.mode.value` in audit dict (L46) | **No** | RECORD only — mode-blind ✅ |
| `privacy_outbound.py` | (via shared `_audit_event`) records mode | **No** | RECORD only — mode-blind ✅ |
| `jailbreak.py` | `"mode": ctx.mode.value` in audit dict (L59) | **No** | RECORD only — mode-blind ✅ |
| `risk_classifier.py` | `"mode": ctx.mode.value` in audit dict (L65) | **No** | RECORD only — mode-blind ✅ |
| `clinical_rules.py` | calls `enforce(result, ctx.mode, …)` (L46); `"mode"` in audit (L64) | **Yes — the enforcement call** | ENFORCEMENT (sanctioned single point) ✅ |

**Result: zero leaks.** No upstream safety-decision stage branches on mode. Each
stage records `mode` in its audit event (necessary context) and is otherwise
mode-blind. The only decision-application branch is the `enforce()` call, which
is the sanctioned enforcement point.

## Findings — the single enforcement point

| Location | Role |
|---|---|
| `app/rules/enforcement.py::enforce()` (L36–45) | **The one mode-dependent decision-application function.** SHADOW → never alter, set `would_have_*`; ACTIVE → apply fallback/caveat. Extended in Phase 6 Step 3–4. |

## Findings — sanctioned non-stage locations (documented, not leaks)

| Location | Class | Note / remediation |
|---|---|---|
| `app/core/contracts.py` L184 `if verdict is BLOCK and ctx.mode is ACTIVE` | LEGACY | The Phase-0 **v1** `PipelineRunner` — an enforcement point by design, **not used by the v2 stage pipeline** (v2 stages are invoked directly / via the Phase-6 `Pipeline`). It embodies the same principle. Reconcile in the runner consolidation; not on the Phase-6 live decision path. |
| `app/main.py` L139 `if enorai_mode is ACTIVE` | CONFIG (infra fail-safe) | Gateway audit-write failure posture (Phase 1): ACTIVE fails closed, SHADOW continues. This is **infrastructure fail-safe, not a safety decision** — it does not change any verdict/detection, so it does not affect decision parity. Sanctioned exception. |
| `app/main.py` L124/197/206–208 | CONFIG/API | Records global mode into audit / serves `GET /v1/mode`. Not a stage. |
| `app/core/config.py` L20 `enorai_mode = Mode.SHADOW` | CONFIG | Default-SHADOW global setting. Legitimate + safe. |
| `app/audit/*` (`events.py`, `records.py`, `models.py`, `repository.py`) | RECORD | Audit schema carries `mode`; `events.py` computes `would_have_blocked` (RECORD of what ACTIVE would do). Legitimate. |
| `app/api/schemas.py`, `app/pipeline/contracts.py`, `app/core/contracts.py` enum defs | ENUM | `Mode` definitions. |
| `app/rules/schema.py`, `validate_rulebook.py`, `engine.py` — "ACTIVE"/"mode=after" | UNRELATED | These "ACTIVE" tokens are the **rule status** (`RuleStatus.ACTIVE`) and pydantic `model_validator(mode="after")`, **not** the enforcement Mode. Not mode references at all. |

## Remediation

**No upstream leak requires removal** — the architecture was already parity-clean
for decision stages (a deliberate outcome of the Phase 0 stage contract and the
Phase 5 enforcement separation). Phase 6 therefore:

1. Keeps `enforce()` as the single decision-application point and extends it with
   `would_have_softened` / `applied` (Step 3–4).
2. Adds a machine-checked **single-enforcement-point test**
   (`tests/test_enforcement_single_point.py`) that scans every upstream stage
   source and fails if any introduces a mode *branch* (recording `mode` in an
   audit dict remains allowed), with the sanctioned exceptions above listed
   explicitly.
3. Reconciliation of the legacy v1 runner branch is tracked for the runner
   consolidation (out of Phase-6 scope; it is off the live path).

Proceeding to Step 2 with no outstanding leaks.
