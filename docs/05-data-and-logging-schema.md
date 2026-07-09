# EnorAI Data & Logging Schema

| Field | Value |
|---|---|
| Document ID | DATA |
| Version | 1.3.0 |
| Status | ACTIVE (§3a LOCKED as part of the Phase 0 contracts; rest PROPOSED until Stage 1 lock) |
| Stage | 1 — Skeleton |
| Last Updated | 2026-07-04 |
| Owner | Tinavo |

This document is the **single source of truth** for every persisted data shape: the Redis token store and the audit/event stores. The logging schema is a "shared technical decision" (PLAN §5) — locked by all three members, changed only with an ADR.

## 1. Governing invariant

> **Real patient identity never lands in durable storage.** Redis (volatile, TTL-bound) is the only place identity mappings exist, and only for the lifetime of a request. Everything durable stores tokens, entity *types*, and hashes.

If the privacy protection is the product's value proposition, the storage layer must exemplify it (Roadmap §9).

## 2. Redis token store (Component 2)

| Property | Value |
|---|---|
| Key pattern | `enorai:tokens:{request_id}` |
| Value | Hash of `token → original_value` (e.g. `PATIENT_1 → "John Smith"`) |
| TTL | 900 s (15 min) — generous vs expected request latency of seconds; auto-expiry is the privacy backstop |
| Persistence | **Disabled** (no RDB/AOF for this keyspace) — identity mappings must not survive a restart onto disk |

Lifecycle: created at tokenization (step 3) → read once at rehydration (step 9) → deleted explicitly on request completion; TTL is the safety net, not the mechanism.

Logged about tokens: **keys only** (`PATIENT_1`, `DOB_1`), never values.

## 2a. Token vault (Phase 2 implementation — supersedes §2 for the privacy engine)

Phase 2 implemented the reversible-token store as **Postgres table
`token_vault`** (Alembic migration `0001_token_vault`) instead of Redis:
values are **Fernet-encrypted at rest** (key from `VAULT_KEY` env var — the
privacy engine refuses to start without it; no default key exists), with
`expires_at = created_at + 24h` and a `purge_expired()` function (production
must schedule it). Unique constraint `(request_id, token)`.

| Column | Notes |
|---|---|
| `request_id`, `tenant_id` | correlation + calling organization |
| `token` | e.g. `<PERSON_1>` |
| `entity_type` | queryable without decrypting |
| `value_encrypted` | Fernet ciphertext — **the only place raw PII may be written, anywhere** |
| `created_at`, `expires_at` | TTL discipline from §2 carries over |

Rationale for the change: encryption-at-rest + a relational uniqueness
constraint + Alembic-managed schema were Phase 2 hard requirements; §2's
"never persisted to disk" invariant is replaced by "never persisted
**unencrypted**", verified by `tests/test_vault.py`. The vault stays inside
hospital infrastructure like every other store.

## 3a. Per-stage audit events (Component 7) — LOCKED Phase 0 contract

Every pipeline stage emits one `AuditEvent` per decision — implemented in `app/audit/events.py`, produced only via `AuditEvent.from_stage_result()` (see [CONTRACT §6](10-pipeline-stage-contract.md)). Persisted one row per event in table `audit_stage_events` (PostgreSQL — [ADR-006](adr/ADR-006-postgres-from-day-one.md)):

| Column | Type | Notes |
|---|---|---|
| `event_id` | UUID PK | |
| `request_id` | UUID | Correlation key — all events of one request |
| `client_id` | text | |
| `mode` | text | `SHADOW` \| `ACTIVE` — regime the decision was made under |
| `stage` | text | Stage name from the CONTRACT §4 registry |
| `direction` | text | `inbound` \| `outbound` |
| `verdict` | text | `pass` \| `flag` \| `block` |
| `would_have_blocked` | bool | True iff verdict=`block` and mode=`SHADOW` — the graduation metric |
| `reasons` | JSON | Rule IDs / pattern names that fired — never raw values |
| `details` | JSON | Explainability payload — never raw values |
| `latency_ms` | numeric | Measured uniformly by the stage base class |
| `timestamp` | timestamptz | Stage completion, UTC |

Component 7's job is therefore an INSERT of this shape, subscribed as a `PipelineRunner` observer.

## 3. Per-request audit summary (Component 7)

One row per request in table `audit_requests` (PostgreSQL — ADR-006), the roll-up over that request's stage events plus gateway-level facts:

| Column | Type | Notes |
|---|---|---|
| `request_id` | UUID PK | Assigned at ingress; the universal correlation key |
| `timestamp` | datetime | Ingress time, UTC |
| `client_id` | text | From the API request |
| `mode` | text | `SHADOW` \| `ACTIVE` — the regime the decision was made under |
| `raw_prompt_hash` | text | SHA-256 of the raw prompt — proves *which* prompt without storing it |
| `scrubbed_prompt` | text | Post-tokenization prompt (tokens, no identities) |
| `detected_entity_types` | JSON | e.g. `["PERSON","PHONE","ID"]` — types and counts, never values |
| `token_map_keys` | JSON | e.g. `["PATIENT_1","PHONE_1"]` |
| `jailbreak_flag` | bool | Component 3 verdict |
| `jailbreak_matches` | JSON | Which patterns/rules fired (explainability) |
| `llm_provider` | text | Provider + model identifier used |
| `llm_response_ref` | text | Tokenized structured response (or hash if size-constrained) |
| `risk_label` | text | `LOW` \| `MEDIUM` \| `HIGH` (Component 5) |
| `risk_signals` | JSON | Which signals scored, with weights (explainability) |
| `triggered_rules` | JSON | Clinical rule IDs that fired, with rule versions (Component 6) |
| `action` | text | `allow` \| `log_only` \| `block` \| `fallback_replace` |
| `would_have_blocked` | bool | Shadow Mode's key metric |
| `final_response` | text | What was actually returned (tokenized form) |
| `latency_ms` | integer | End-to-end |

**Action vocabulary** (shared with the API layer — one vocabulary everywhere):

| Action | Meaning |
|---|---|
| `allow` | Passed all checks; original answer delivered |
| `log_only` | Violation found; Shadow Mode; original answer still delivered |
| `block` | Refused with no substitute answer (e.g., jailbreak in Active Mode) |
| `fallback_replace` | Violation found; Active Mode; safe fallback delivered instead |
| `error` | Request failed before a safety decision was possible (validation failure, provider failure, internal error) — added v1.2 when the walking skeleton showed failures need an audit action too |

> **Implementation status (Stage 1 walking skeleton):** `audit_requests` is live in Postgres with the skeleton column slice — `request_id, timestamp, client_id, mode, endpoint, prompt_sha256, response_sha256, llm_provider, llm_model, status_code, action, error, latency_ms` (`app/audit/models.py`). Until Component 2 exists there is no scrubbed text, so the store holds **hashes only** — `scrubbed_prompt`/`llm_response_ref` and the safety columns join the row as their components land. One row is written per request, **including failures** (that is what the `error` action is for).

## 4. System event schema

Table `system_events` — what happened to *the system*, as distinct from any one request:

| Column | Type | Notes |
|---|---|---|
| `event_id` | UUID PK | |
| `timestamp` | datetime | |
| `severity` | text | `INFO` \| `WARN` \| `ERROR` |
| `event_type` | text | e.g. `redis_disconnect`, `provider_timeout`, `mode_switch`, `startup`, `rule_set_loaded` |
| `detail` | JSON | Structured payload (e.g. old/new mode, provider latency) |
| `request_id` | UUID nullable | Set when the event is attributable to one request |

Mode switches (Component 8) **always** produce a `mode_switch` event — who/when/from/to.

## 5. Clinical rule registry (Component 6)

Rules are data. Table (or versioned YAML file loaded at startup — Stage 4 decision) `clinical_rules`:

| Field | Notes |
|---|---|
| `rule_id` | Stable ID, e.g. `R-017` — referenced by audit events, dashboard, and conversation |
| `description` | Human-readable statement of the constraint |
| `source` | **Mandatory provenance**: guideline/formulary/protocol citation |
| `condition` | Machine-evaluable condition over the structured response + patient context |
| `action_on_violation` | `flag` \| `block` |
| `version` | Bumped on any change; audit events record the version that fired |
| `status` | `active` \| `retired` |

## 6. Structured application logs

Runtime logs (stdout/file) are **structured JSON lines**, one event per line, carrying `request_id` wherever applicable — same privacy rules as the audit store (tokens and hashes only). Console logs are ephemeral convenience; the audit store is the record.

## 7. What is NEVER stored anywhere durable

- Raw patient names, addresses, phone numbers, national IDs, or any identifier value
- Raw (pre-scrub) prompts — only their SHA-256 hashes
- API keys, passwords, authentication secrets
- Token **values** (only token keys)

Acceptance check (TEST suite): after a full demo run, a case-insensitive search of every durable store and log file for each test patient's real identifiers returns **zero hits**.

## 8. Retention (MVP posture)

Dev/demo: audit data kept indefinitely on `D:\EnorAI` volumes (it contains no identities, so retention is a storage question, not a privacy one). Production retention/erasure policy is a post-MVP compliance work item — flagged, not solved, here.
