# ADR-014: Fail closed by default; the guarded pipeline is the live path

- **Status:** ACCEPTED (proposed 2026-07-05, pending team review)
- **Date:** 2026-07-05
- **Deciders:** team

## Context

Phases 1–7 made EnorAI work on the happy path; Phase 8 makes it fail safely.
A privacy-and-safety proxy that, under failure or load, silently passes traffic
unchecked is *worse than no proxy* — it gives false assurance exactly when the
system is stressed. But fail-closed has a real cost: if EnorAI is on the
critical path and fails closed, the hospital's AI features go down with it. That
trade must be a conscious, documented decision, not an accident.

## Decision

1. **Fail closed by default.** When EnorAI cannot guarantee a safe outcome it
   returns a controlled block/error, never an unchecked/un-scrubbed
   request/response. Availability is subordinate to safety.
2. **Two-tier policy** (docs/phase8_failure_modes.md): privacy-critical failures
   fail closed in **both** modes (shadow still sends real prompts to the LLM);
   other failures fail closed in **ACTIVE**, log-and-pass-raw in **SHADOW**.
   Centralized in `SafetyFailure` + `GuardedProxy` so behaviour is uniform.
3. **A crashed safety check is not a passed safety check** — a stage exception
   blocks (ACTIVE) or, for a non-privacy guard in SHADOW, is logged and the
   observer skipped; it is never treated as a pass that lets unchecked content
   through in ACTIVE.
4. **Startup refuses** in ACTIVE with an invalid/empty rulebook (F7) or a missing
   required secret (F8) — never enforce silently on no rules or no key.
5. **The guarded pipeline is the live request path** (the runner consolidation):
   `/v1/chat/completions` runs inbound guards → LLM → outbound guards with
   fail-closed semantics when `pipeline_enabled`. It is **off by default** and
   enabled per-tenant after load sizing.
6. **The trade is documented, not hidden:** what the hospital experiences on
   fail-closed is specified, and the knobs (timeout, mode, future degraded-mode)
   are exposed for per-tenant tuning.

## Alternatives considered

- **Fail open under load/failure (favour availability):** rejected — it defeats
  the product's reason to exist; a fabricated dose or a PII leak sailing through
  with the green light on is the exact harm we prevent.
- **Swallow failures with try/except and continue:** rejected — a silently
  swallowed guard failure is an unchecked response with no signal; every failure
  is turned into an explicit, safe decision instead.
- **Enable the guarded pipeline on the live path by default:** rejected for now —
  the NER stage's capacity ceiling (~80 rps/process, measured) needs per-tenant
  sizing first; the path is built, tested, and fail-closed, but opt-in.

## Consequences

- Every failure mode has a designed safe behaviour and a test proving no
  unchecked content reaches a client in ACTIVE.
- The hospital accepts that, under a safety-dependency outage, AI features pause
  rather than degrade silently — a deliberate, tunable trade.
- Capacity and HA limits are now measured and on the residual-risk register;
  scaling is a deployment change (workers/LB), not a code change.
