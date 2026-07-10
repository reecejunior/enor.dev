# ADR-013: The review dashboard is a read-only window over the audit store

- **Status:** ACCEPTED (proposed 2026-07-05, pending team review)
- **Date:** 2026-07-05
- **Deciders:** team

## Context

Component 9 is the internal review dashboard. The temptation with any dashboard
is to "enrich" the view by joining back to source data — which, for EnorAI,
means the one place a human looks becoming the one place raw patient content
leaks. Everything upstream worked to keep prompt/response text and PII values
out of the audit store; the dashboard must not undo that.

## Decision

1. **Read-only.** Exactly three GET endpoints (`/dashboard/requests`,
   `/dashboard/requests/{id}`, `/dashboard/overview`); zero write methods
   anywhere (asserted by test). No rule editing, mode switching, replay, or user
   management — that is admin tooling, out of scope.
2. **Audit store ONLY.** The dashboard package imports neither the token vault
   nor the detokenizer and has no code path to source content. It renders
   counts, ids, categories, tiers, verdicts, latencies, hashes — never clinical
   text or identity. A canary test + an import-scan test + a persistence
   allow-list test are the gate.
3. **Content-free persistence allow-list.** The stage-event → row mapping copies
   only an explicit allow-list of content-free keys into `details`
   (`_SAFE_DETAIL_KEYS`); the whole payload is never copied, so content cannot
   enter the store to be shown.
4. **Latency as p50/p95/p99, p95 primary** — never a lone average (averages hide
   the tail that matters to a technical evaluator).
5. **Placeholder auth, fail-closed.** A required internal key header, empty-key
   ⇒ 401. Real SSO/RBAC is a later phase; the point now is to never be
   accidentally unauthenticated.
6. **Stack:** FastAPI + async SQLAlchemy + Pydantic; React + TypeScript + Vite +
   Tailwind SPA built to static files and served by FastAPI. No icon library,
   no emojis; status by label + shape + colour (colourblind-safe for a safety
   tool). Mounted into the main gateway at `/dashboard/*` + `/dashboard/ui`.

## Alternatives considered

- **Join dashboard views back to source (vault/detokenizer) for richer context:**
  rejected — it is exactly the content-leak the whole product prevents; the
  dashboard has no business touching identity.
- **A single average latency number:** rejected — hides the tail; percentiles
  are the honest answer to "how much do you slow us down."
- **Add admin controls (edit rules, flip mode) to the same UI:** rejected as
  scope creep; a read-only window and a write-capable admin console are
  different tools with different blast radius.

## Consequences

- The dashboard is a safe, low-blast-radius surface: worst case, a key-holder
  sees decision counts, never patient data.
- Its richness depends on the audit store; anything not logged upstream is not
  shown (and not reconstructed) — an honest, documented limitation.
- The lossy stage-event persistence mapping was fixed to persist already-emitted
  content-free decision metadata; future stages must keep to the allow-list.
