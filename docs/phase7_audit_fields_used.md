# Phase 7 — Audit Fields Consumed by the Dashboard

| Field | Value |
|---|---|
| Document ID | P7-AUDIT-FIELDS |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 7 — Review Dashboard |
| Date | 2026-07-05 |

The dashboard reads the **audit store only** (`audit_stage_events`,
`audit_requests`). It never queries the token vault, never calls the
detokenizer, and never reconstructs any field from source. Every field below is
a count, id, category, tier, verdict, boolean, hash, or timestamp — **no raw
patient content**.

## `audit_stage_events` (primary source)

| Column | Type | Dashboard use | Content-free? |
|---|---|---|---|
| `request_id` | str | group stage events into a request; detail lookup | ✅ id |
| `client_id` | str | tenant column / filter | ✅ id |
| `mode` | str | mode badge / filter | ✅ enum |
| `stage` | str | stage-journey ordering & labels | ✅ enum |
| `direction` | str | (context) | ✅ enum |
| `verdict` | str | per-stage + terminal verdict badge / filter | ✅ enum |
| `would_have_blocked` | bool | "would block" badge (shadow evidence) | ✅ bool |
| `reasons` | JSON (list of str) | fired rule ids / category names in detail view | ✅ ids only |
| `details` | JSON (dict) | counts & tiers (see allow-list below) | ✅ counts/ids/bools |
| `latency_ms` | float | per-stage + total added latency, percentiles | ✅ number |
| `timestamp` | datetime | list ordering, date-range filter, pagination cursor | ✅ time |

### `details` JSON allow-list (content-free by construction)

The stage payloads are persisted into `details` via an **explicit allow-list**
in `app/audit/repository.py::_SAFE_DETAIL_KEYS` — the whole payload is never
copied. Keys: `entity_counts`, `category_counts`, `risk_tier`, `risk_tier_in`,
`score`, `fired_rules`, `would_have_softened`, `applied`, `restored_tokens`.

## `audit_requests` (request backbone)

| Column | Dashboard use |
|---|---|
| `request_id`, `timestamp`, `client_id`, `mode` | request identity / listing |
| `action` | terminal enforcement action (allow/log_only/block/fallback_replace/error) |
| `latency_ms` | gateway-measured request latency (cross-check) |
| `status_code` | (context) |
| `prompt_sha256`, `response_sha256` | shown as **hashes only** (never resolved) |

Explicitly **NOT** consumed: there are no prompt/response text columns to
consume — the store never held them.

## Gap found and resolved (honest note)

**Gap:** the pre-Phase-7 `stage_event_row_from_payload` mapping was **lossy** —
it hardcoded `would_have_blocked=False` and persisted only
`details={"entity_counts": …}`, dropping `risk_tier`, `would_have_softened`,
`applied`, `score`, `fired_rules`, `category_counts` that the stages **already
emit**.

**Resolution (Phase 7):** the mapping now persists those already-emitted,
**content-free** keys via the `_SAFE_DETAIL_KEYS` allow-list, and honours the
payload's `would_have_blocked`. This is not fabrication or source
reconstruction — it persists decision metadata the stages already produce into
the existing `details` JSON column. Without this, the dashboard could not
truthfully show risk tier or would-have-softened.

## Dependency (honest limitation)

`audit_stage_events` rows are written when the guard pipeline runs
(`insert_stage_event`). The live proxy currently persists request-level rows
(`audit_requests`); full per-stage population in production lands with the
runner consolidation. The dashboard renders exactly what the store contains —
anything not logged upstream cannot be shown here (stated in the report).
