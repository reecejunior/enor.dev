# Phase 8 — Failure-Mode Inventory (design before test)

| Field | Value |
|---|---|
| Document ID | P8-FAILURE-MODES |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 8 — Hardening |
| Date | 2026-07-05 |
| Owner | Winston / Tinavo |

## Governing principle

**When EnorAI cannot do its job, it fails CLOSED, not OPEN.** A privacy-and-
safety proxy that silently passes traffic through unchecked under failure is
*worse than no proxy* — it gives false assurance precisely when the system is
stressed. Availability is not the top priority; **safe behaviour is.** For every
failure the one question is: *did an unchecked or un-scrubbed request/response
reach anyone?* If yes, that is a critical defect regardless of uptime.

## The two-tier fail-closed policy (the centralizing rule)

Not every failure is equal, and mode matters. The nuance the roadmap insists on:
**shadow mode still sends real prompts to the LLM**, so a *privacy* failure is
live even in SHADOW. Therefore failures split into two tiers:

- **Tier 1 — privacy-critical** (detection/tokenization/vault). If we cannot
  guarantee PII was scrubbed and reversibly stored, sending to the LLM risks a
  real PII leak — **so we fail closed in BOTH modes** (block/refuse, no LLM
  call). Shadow is not exempt.
- **Tier 2 — enforcement / audit / non-privacy guards** (jailbreak, risk,
  clinical rules, audit write). These affect *whether a decision is enforced or
  recorded*, not whether PII leaked (the prompt was already scrubbed). So we
  **fail closed in ACTIVE** (block + controlled response), and in **SHADOW we
  log the failure and pass the raw response** — shadow is observe-only and not
  enforcing, and taking the hospital's traffic down for a system that is not
  even blocking would be the wrong trade.

`SafetyFailure` carries `privacy_critical: bool`; one central handler applies
the tier rule uniformly (implemented in `app/pipeline/runner.py`).

## Inventory

| # | Failure | Question | Intended safe behaviour (ACTIVE) | SHADOW | Tier |
|---|---|---|---|---|---|
| F1 | **Postgres audit write fails** | Can't log the decision — still serve? | **Fail closed:** controlled `503 safety_dependency_unavailable`; the LLM response is NOT delivered. The failure itself is written to a **fallback log** (structured stderr) so the incident is recorded even when the DB is what's down. | Log the audit failure to the fallback log and **serve the raw response** (shadow is observe-only; the prompt was already scrubbed, so no privacy leak; failing closed would break hospital traffic for a non-enforcing system). | 2 |
| F2 | **PII detection/analyzer throws** | Don't know if PII is present | **Fail closed both modes:** block / controlled refusal; **no LLM call.** An unknown-PII prompt must never reach the model. | **Fail closed** (same) — privacy is live in shadow. | 1 |
| F3 | **Token vault WRITE fails** | Can't store the reversible mapping | **Fail closed both modes:** refuse; no LLM call. Reversibility is part of the privacy contract; without it we do not proceed. | **Fail closed** (same). | 1 |
| F4 | **Token vault READ fails** (detokenize) | Response has tokens we can't reverse | Return a **controlled fallback** ("response could not be finalized"); **never guess the mapping**, never present a raw token as if it were content (tokens are opaque placeholders, not PII, but a `<PERSON_1>`-laden answer is useless — so fallback). | Same controlled fallback (this is an error path, not an enforcement decision — parity does not apply to errors). | 1* |
| F5 | **LLM timeout / 5xx / rate-limit** | Upstream model unavailable | **Controlled error/fallback:** bounded retries with backoff (Phase 1 provider), then `502/504`; **never a partial/garbled response passed as validated.** | Same controlled error. | 2 |
| F6 | **A pipeline stage throws** (bug/edge) | A guard crashed | **Fail closed:** a crashed guard is NOT a passed guard. Inbound/privacy stage crash → Tier 1 (both modes block). Non-privacy guard crash → Tier 2 (ACTIVE block). | Privacy stage crash → block; non-privacy guard crash → log + pass raw. | 1 or 2 by stage |
| F7 | **Rulebook fails to load / malformed / zero ACTIVE rules** | Engine has no rules | **Refuse to start in ACTIVE** with an invalid or empty ruleset — never run ACTIVE enforcement on a silently-empty ruleset. | May start (observe-only) but logs a prominent warning; the review tooling flags "no active rules". | — |
| F8 | **VAULT_KEY / required secret missing** | Can't encrypt at rest | **App refuses to start** (Phase 2 policy; confirmed + tested here). | Same — refuses to start. | — |
| F9 | **Latency budget exceeded** (slow stage / total) | Pipeline too slow | Bounded **per-request total timeout**; on timeout, a **fail-closed decision**: Tier-1 timeout (privacy/inbound) → block both modes; Tier-2 timeout → ACTIVE block, SHADOW log + pass raw. | Per tier above. | 1 or 2 |

\* F4 is privacy-adjacent: it can never *leak* PII (it fails to *reveal* tokens),
so the safe behaviour is a clean fallback rather than exposing tokens; treated
as fail-closed (controlled fallback) in both modes.

## What the hospital experiences when fail-closed triggers (the documented cost)

Fail-closed is a **deliberate safety-over-availability trade**, made conscious
here rather than hidden:

- **ACTIVE, Tier 1/2 fail-closed:** the calling hospital app receives a clean
  `503` with body `{"error": "safety_dependency_unavailable", ...}` (or a
  fallback completion for outbound failures). The clinician's AI feature is
  **temporarily unavailable** — by design, because EnorAI could not guarantee a
  safe answer. It does not return a wrong or unchecked one.
- **SHADOW, Tier 2 failure:** the hospital app is **unaffected** (raw response
  served); the failure is logged for the review loop. Shadow never trades the
  hospital's availability for a decision it is not enforcing.
- **SHADOW, Tier 1 failure:** the app **does** see a refusal — privacy cannot be
  waived even in shadow.

The knobs to tune this per-tenant later (documented, not silently baked in):
per-request timeout (`ENORAI_PIPELINE_TIMEOUT_MS`), the mode itself (SHADOW vs
ACTIVE), and — future — a per-tenant "degraded mode" that could allow Tier-2
pass-through under sustained audit outage. For now the default is the safe one.

## Chaos harness (how each failure is forced deterministically)

`app/pipeline/failures.py::Chaos` arms named failure points from the
`ENORAI_CHAOS` env var (comma-separated) or an injected set, and
`chaos.trip(point)` raises the corresponding `SafetyFailure` at that point.
Points: `audit_write`, `pii_analyzer`, `vault_write`, `vault_read`,
`llm_call`, `guard_stage`, `pipeline_timeout`. Each maps to a row above and is
exercised by `tests/test_fail_closed.py`.
