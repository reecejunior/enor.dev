# Phase 7 Report — Internal Review Dashboard

| Field | Value |
|---|---|
| Document ID | P7-REPORT |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 7 — Review Dashboard |
| Date | 2026-07-05 |
| Owner | Winston / Tinavo |

A read-only window over the audit store. It adds **no business logic and no
safety logic** — every decision it shows was made and logged upstream. Backend:
FastAPI + async SQLAlchemy + Pydantic v2. Frontend: React + TypeScript + Vite +
Tailwind (as requested), served as static files by FastAPI; no icon library, no
emojis — status is shown by label + shape + colour.

## 1. What it is (and is not)

**Is:** three read-only surfaces — a requests list, a single-request stage
journey, and a counters/overview panel. **Is not:** any write path — no rule
editing, no mode switching, no replay, no user management. A test asserts the
router exposes zero write methods.

## 2. The one safety-critical guarantee

The dashboard reads the **audit store only**. It never queries the token vault,
never calls the detokenizer, and never reconstructs a field from source. It
shows counts, categories, rule ids, tiers, verdicts, latencies, hashes — **never
prompt text, response text, PII values, or detokenized names.**

Proven by `tests/test_no_content_exposure.py`:
- no dashboard module imports a vault or detokenizer (import-statement scan);
- endpoint responses contain none of a set of planted patient **canary** strings;
- the persistence allow-list strips any content-bearing key before it can enter
  the store (a smuggled `raw_prompt`/`response_text`/`pii_values` is dropped).

## 3. Audit fields consumed + the gap I found

Full list: [phase7_audit_fields_used.md](phase7_audit_fields_used.md). All fields
are content-free.

**Gap found & resolved:** the pre-Phase-7 stage-event persistence mapping was
**lossy** — it hardcoded `would_have_blocked=False` and kept only
`entity_counts` in `details`, dropping `risk_tier`, `would_have_softened`,
`applied`, `score`, `fired_rules` that the stages already emit. I fixed the
mapping to persist those already-emitted, **content-free** keys via an explicit
allow-list (`_SAFE_DETAIL_KEYS`) and to honour the payload's
`would_have_blocked`. This is persistence of existing decision metadata into the
existing `details` JSON column — not fabrication or source reconstruction.

## 4. The three surfaces

**Requests list** — a dense, scannable table (time, request id, tenant, mode,
verdict, risk tier, PII count, jailbreak flag, latency). The verdict and mode
**status chips are the visual anchor**: PASS is a green dot, FLAG an amber
diamond outline, BLOCK a red filled square, and a shadow **WOULD BLOCK** is a
distinct amber ring — so a compliance officer spots real blocks and
would-have-blocks instantly, and colourblind operators read the shape + label.
Filters (tenant, mode, verdict, tier, date) are URL-encoded so a view is
shareable. Empty state gives a direction, not a mood.

**Request detail** — the stage-by-stage "flight recorder": a vertical timeline
of the five pipeline stages in execution order, each with its verdict, fired
rule ids rendered readably (e.g. "Paracetamol daily ceiling"), content-free
detail counts, and stage latency; a header summary (verdict, would-have-blocked,
enforcement applied, total latency). Where a rule fired, its **rule id** is shown
(audit metadata, safe) — never the blocked response or fallback body.

**Overview** — four headline counters (Requests, Blocks, Would-block, PII,
Jailbreak flags) plus the latency panel with **p95 given visual primacy** (large
tabular-nums), p50/p99 secondary, and a minimal single-series volume sparkline.
Never a lone average.

## 5. Latency percentiles

Displayed as **p50 / p95 / p99** (nearest-rank), p95 primary. Verified against a
hand-computed fixture in `tests/test_overview_math.py` (e.g. totals 1..10 →
p50 = 5, p95 = 10, p99 = 10).

## 6. Auth (placeholder) + what's deferred

All three endpoints sit behind a placeholder dependency requiring a matching
`X-EnorAI-Dashboard-Key` header; it **fails closed** if the configured key is
empty (never accidentally unauthenticated). **Real SSO/RBAC is a later phase.**
The pagination hard cap (200) is enforced server-side (clamped).

## 7. Results

| Check | Result |
|---|---|
| readonly-router (no write methods; auth required; cap enforced) | ✅ `test_dashboard_readonly.py` |
| no-content-exposure (canary + no vault/detokenizer import + allow-list) | ✅ `test_no_content_exposure.py` |
| overview math (counters + p50/p95/p99) | ✅ `test_overview_math.py` |
| filters (tenant/mode/verdict/tier/date narrow correctly) | ✅ `test_filters.py` |
| full suite | **427 passed** |
| frontend build | ✅ `tsc -b && vite build` (37 modules) |
| end-to-end (seeded Postgres → API → UI serves) | ✅ verified on :8000 and standalone :8100 |

## 8. Limitations (honest)

- **The dashboard is only as good as the audit store.** Anything not logged
  upstream cannot be shown; it does not (and must not) reconstruct it.
- **Per-stage rows are populated when the guard pipeline runs** (`insert_stage_event`);
  the live proxy currently persists request-level rows, so full per-stage detail
  in production lands with the runner consolidation. The dashboard renders
  exactly what the store contains.
- **Verdict/risk-tier list filters are applied post-aggregation** over a bounded
  recent-request window; tenant/mode/date drive pagination. Documented in the
  service.
- Placeholder auth only; real SSO/RBAC deferred.

## 9. Reproduce

```
# backend tests (venv at .venv; Postgres: docker compose up -d postgres)
.venv\Scripts\python -m pytest tests\test_dashboard_readonly.py tests\test_no_content_exposure.py tests\test_overview_math.py tests\test_filters.py -q
# build the UI
cd app\dashboard\frontend && npm install && npm run build
# run locally with demo data
.venv\Scripts\python scripts\seed_dashboard_demo.py
.venv\Scripts\python scripts\run_dashboard.py         # http://127.0.0.1:8100/dashboard/ui/
```
