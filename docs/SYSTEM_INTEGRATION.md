# System Integration — How the Three Repositories Connect

| Field | Value |
|---|---|
| Document ID | SYS-INTEGRATION |
| Version | 1.2.0 |
| Status | ACTIVE |
| Stage | 9 — Integration |
| Date | 2026-07-07 |

This document explains, end to end, how the EnorAI product's repositories connect
into one running system. For the **live** deployment (URLs, TLS, LLM, ops) see
[PRODUCTION.md](PRODUCTION.md); for automated deploys see [CD_PIPELINE.md](CD_PIPELINE.md).

## Live URLs

| URL | App |
|---|---|
| https://enorai.shopivell.com | Developer site + API gateway |
| https://solace.shopivell.com | Solace therapeutic chatbot |
| https://enorai-api.shopivell.com | Core safety middleware engine (service-key protected) |

## The three repositories

| Repo | Role | Tech | Deployed |
|---|---|---|---|
| **reecejunior/enor.dev** | Developer **site** — docs + interactive playground | React 19 + Vite + Tailwind (prerendered) | `web` container (nginx) |
| **winston16-code/enorAi_dev_backend** | Public **API gateway** — keys, rate limits, usage, the documented endpoints | FastAPI + SQLite | `backend` container |
| **winston16-code/EnorAi-middleware-layer** | Core **safety engine** — Presidio PHI, risk classifier, cited clinical rules | FastAPI + Presidio + Postgres | `enorai` container (this repo) |

## The layered architecture

```
   Browser
     │  (same-origin HTTPS)
     ▼
 ┌─────────────────────────────┐
 │ web  (nginx)                │  serves the prerendered enor.dev site AND
 │                             │  reverse-proxies /v1 + /dashboard/* ─┐
 └─────────────────────────────┘                                     │
                                                                     ▼
 ┌──────────────────────────────────────────────────────────────────────┐
 │ backend  (enorAi_dev_backend — the API GATEWAY)                        │
 │   • Bearer API-key auth (enor_live_/enor_test_)                        │
 │   • per-key rate limiting + usage metering                            │
 │   • accounts + key management (dashboard)                             │
 │   • persists the reversible token map (encrypted, its concern)        │
 │                                                                        │
 │   /v1/inbound/tokenize ─┐   /v1/outbound/validate ─┐                   │
 └─────────────────────────┼───────────────────────────┼─────────────────┘
                           │  X-EnorAI-Service-Key      │  (falls back to local
                           ▼  (service-to-service)      ▼   engines if unreachable)
 ┌──────────────────────────────────────────────────────────────────────┐
 │ enorai  (EnorAi-middleware-layer — the CORE ENGINE, this repo)         │
 │   POST /engine/v1/tokenize  → PrivacyAnalyzer (Presidio + ZW) +        │
 │                               deterministic tokenizer                  │
 │   POST /engine/v1/validate  → RiskClassifier + ClinicalRulesEngine     │
 │   (stateless: returns the token map inline; persists nothing here)     │
 └──────────────────────────────────────────────────────────────────────┘
```

**Separation of concerns:**
- The **gateway** owns *who you are and what you're allowed to do* — identity,
  API keys, rate limits, usage, and storing the reversible token map.
- The **core engine** owns *the actual safety logic* — real PHI detection and
  tokenization, real clinical validation. It is stateless and content-free at
  this boundary.

## Request flow — PHI scrubbing (`/v1/inbound/tokenize`)

1. Browser (or a customer app) sends `POST /v1/inbound/tokenize` with a Bearer
   API key. In the browser case, nginx proxies it same-origin to the gateway.
2. **Gateway** validates the key, enforces the rate limit, records usage.
3. Gateway calls the **core engine** `POST /engine/v1/tokenize` with the shared
   `X-EnorAI-Service-Key`.
4. **Core** runs Presidio + ZW recognizers, tokenizes deterministically, and
   returns `{scrubbed_text, token_map, entities_found}` — statelessly.
5. **Gateway** stores the `token_map` **encrypted** under a `token_map_id` (its
   responsibility), and returns the documented response to the caller.
6. Later, `/v1/inbound/detokenize` restores originals from that stored map.

If the core engine is unreachable, the gateway falls back to its **local lean
engine** (regex PHI) so the API stays available — a deliberate fail-safe, logged.

## Request flow — clinical validation (`/v1/outbound/validate`)

1. Gateway (key-authed, rate-limited) calls the core `POST /engine/v1/validate`.
2. **Core** runs the `RiskClassifier` (tier) and `ClinicalRulesEngine` (verdict
   over the cited rulebook), maps them to the public `passed`/`flagged` +
   confidence + `route_to_human` contract, and returns the underlying verdict/
   tier/fired-rule ids for transparency.
3. Gateway returns the documented response. (Fallback to local heuristic engine
   if the core is unreachable.)

## Networking & secrets

- **web → backend:** same-origin via nginx `proxy_pass` (no CORS).
- **backend → engine:** HTTP with a shared `X-EnorAI-Service-Key`. In the live
  deployment the gateway reaches the engine over the host gateway
  (`http://host.docker.internal:8000` → the middleware's published port); the
  engine endpoints are service-key protected so they are not an open surface.
- **Secrets:** the gateway's `ENORAI_SESSION_SECRET`, the shared
  `ENGINE_SERVICE_KEY` (both services), and the middleware's usual secrets — all
  from environment, none in git.

## Why this shape (industry rationale)

This is a standard **API-gateway → microservice** layering:

- The **source of truth for safety logic stays in one repo** (this one); the
  gateway never re-implements or forks it.
- The two services are **independently deployable and owned** — the gateway can
  ship rate-limit/billing changes without touching the engine, and vice versa.
- The **heavy dependency (Presidio/spaCy) stays in the engine**, keeping the
  gateway image small.
- **Graceful degradation** (gateway → local fallback) keeps the public API
  available even if the engine is briefly down, while preferring the real engine.

## Fourth consumer — the therapeutic chatbot

`chimutashureece-afk/enorai-therapeutic-chatbot` (a Next.js "Solace" chatbot)
also connects to this middleware, via a dedicated endpoint:

```
 chatbot (Next.js /api/chat) ──► POST /engine/v1/chat {message}
                                   (X-EnorAI-Service-Key)
                                        │
                                        ▼  in this middleware:
   1. scrub PHI from the message (Presidio + ZW recognizers)
   2. generate a therapeutic reply via the configured LLM (Solace system prompt)
   3. validate the reply (risk classifier + clinical rules) -> trust_score
   4. detokenize any restored PHI
                                        │
                                        ▼
                              { response, trust_score }
```

The chatbot treats `trust_score < 0.4` as high-risk and surfaces a safety note;
it falls back to its own direct-LLM path if the middleware is unreachable. So
the *full* therapeutic exchange — the user's message in, the model's reply out —
is wrapped by real PHI scrubbing and real clinical validation. Set the
middleware's LLM (`LLM_BASE_URL`/`LLM_API_KEY`/`LLM_MODEL`) to a real provider
for genuine therapeutic replies; the safety layer is real regardless of the LLM.

## Enabling the Engine API

Set on the middleware deployment: `ENGINE_API_ENABLED=true` and a strong
`ENGINE_SERVICE_KEY`. Set on the gateway: `ENORAI_MIDDLEWARE_URL` and the same
`ENORAI_MIDDLEWARE_SERVICE_KEY`. Set on the chatbot: `MIDDLEWARE_ENGINE_URL`
(this middleware's origin) and `MIDDLEWARE_ENGINE_KEY` (the same service key).
See each repo's deployment docs.
