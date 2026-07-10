# EnorAI API Contract

| Field | Value |
|---|---|
| Document ID | API |
| Version | 2.0.0 |
| Status | ACTIVE (proxy surface implemented; lock at Stage 1 exit) |
| Stage | 1 — Skeleton |
| Last Updated | 2026-07-04 |
| Owner | Tinavo |

> **Locking rule:** the schemas below are locked at the end of Stage 1 by agreement of all three team members (this is a "shared technical decision" per PLAN §5). After locking, any change is MAJOR-version and requires an ADR. Modules integrate against this document, not against each other's code.

## 1. Conventions

- Base URL (local dev): `http://localhost:8000`
- All bodies are JSON, UTF-8. All timestamps are ISO-8601 UTC.
- Every proxied response carries the `X-EnorAI-Request-Id` header — the correlation key into the audit store.
- Optional `x-client-id` request header identifies the calling application in audit rows (defaults to `unknown`).
- Authentication for the MVP: static API key header `X-EnorAI-Key` (from `.env`) — **not yet enforced in the skeleton**; enforcement lands with the inbound pipeline. Real authn/authz is post-MVP.

## 2. `POST /v1/chat/completions` — the proxy endpoint (OpenAI-compatible, ADR-007)

The one route hospital applications call — **in the OpenAI chat-completions wire format**, so any OpenAI-compatible client works by changing its base URL and nothing else. Implemented in `app/main.py` + `app/api/openai_schemas.py`; verified end-to-end 2026-07-04.

> The custom `/v1/chat` envelope of API 1.0.0 was superseded by [ADR-007](adr/ADR-007-openai-compatible-proxy-surface.md) before implementation. This is the MAJOR bump 1.0.0 → 2.0.0.

### Request

Standard OpenAI shape. EnorAI validates only what it must (`messages` non-empty; `stream` handled below) and **forwards all other fields untouched**, including ones it doesn't know:

```json
{
  "model": "gpt-4o-mini",
  "messages": [
    {"role": "system", "content": "You are a medical assistant."},
    {"role": "user", "content": "Recommend treatment for mild hypertension."}
  ],
  "temperature": 0.2
}
```

- `model` is optional; EnorAI injects `LLM_MODEL` from configuration when omitted.
- `stream: true` → **400** `stream_not_supported`. A middleware that validates responses cannot honestly stream tokens it has not yet checked (ADR-007 §3).
- Patient clinical context for the rule engine (C6): carried as a vendor extension field — **design due at Stage 4**; open contract question tracked here.

### Response — 200

The upstream provider's response body, byte-for-byte semantics preserved (standard `chat.completion` object). EnorAI's presence shows only in the `X-EnorAI-Request-Id` header. In Active Mode, later stages may substitute safety fallbacks into `choices[0].message.content` — shape stays OpenAI-compatible either way.

### Errors

All error bodies: `{"error": "<code>", "request_id": "...", "detail": ...}`.

| HTTP | Code | When |
|---|---|---|
| 400 | `stream_not_supported` | `stream: true` requested |
| 400 | `upstream_rejected_request` | Provider returned 4xx (our/client request invalid) — never retried |
| 422 | — (Pydantic detail) | Schema validation failed at the boundary |
| 502 | `upstream_unavailable` | Provider transport failure / 5xx / 429 after retries |
| 504 | `upstream_timeout` | Provider timed out after retries |
| 503 | `safety_dependency_unavailable` | Fail-closed: audit store write failed in ACTIVE mode (later: Redis down) |
| 500 | `internal_error` | Unhandled failure (audited) |

Fail-closed conditions are 503 by design: the system refuses to operate without its safety dependencies (ARCH §7). Retry policy (timeouts/429/5xx retried with identical payload, max 2, backoff; 4xx never): SPEC C4, tested in `tests/test_provider_retry.py`.

### Audit guarantee

Every request to this endpoint — success, refusal, or failure — produces exactly one row in `audit_requests` with latency (DATA §3), written by the gateway's audit middleware. The audit-action vocabulary adds `error` for requests that failed before a safety decision was possible.

## 3. Operational endpoints

| Route | Purpose |
|---|---|
| `GET /v1/health` | Liveness + dependency status (Redis, audit store, provider reachability) |
| `GET /v1/mode` | Current mode (`SHADOW`/`ACTIVE`) |
| `POST /v1/mode` | Switch mode (API-key protected; every switch writes an audit event) |

## 4. Internal contract: LLM structured output

Per [ADR-002](adr/ADR-002-structured-llm-output.md), Component 4 instructs the model to answer **only** in this JSON envelope. This schema is internal (never exposed to the hospital app) but is contract-locked the same way, because Component 6 depends on it.

```json
{
  "answer_text": "Start [PATIENT_1] on Lisinopril 10 mg daily. Monitor blood pressure weekly.",
  "recommendations": [
    {
      "drug": "Lisinopril",
      "dose_value": 10,
      "dose_unit": "mg",
      "frequency": "daily"
    }
  ],
  "certainty": "qualified",
  "escalation_advised": false
}
```

| Field | Notes |
|---|---|
| `answer_text` | The prose the clinician ultimately sees (tokenized until rehydration). |
| `recommendations[]` | Machine-checkable structure the rule engine validates. Empty array when the answer makes no prescription-type claim. |
| `certainty` | `definitive | qualified | uncertain` — feeds the overconfidence risk signal (Component 5). |
| `escalation_advised` | Whether the answer tells the user to seek professional/emergency care. |

**Malformed or missing structure ⇒ the response is unvalidatable ⇒ fail closed in Active Mode** (SPEC Component 4).

## 5. Contract change log

| Date | Version | Change |
|---|---|---|
| 2026-07-04 | 2.0.0 | **MAJOR:** proxy surface replaced with OpenAI chat-completions format (ADR-007); custom `/v1/chat` envelope removed; error model expanded (400/502/504, `error` action); `X-EnorAI-Request-Id` header; implemented + verified |
| 2026-07-04 | 1.0.0 | Initial proposed contract (Stage 0) |
