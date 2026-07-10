# ADR-015: Expose the real engines as an internal Engine API for the public gateway

- **Status:** ACCEPTED (proposed 2026-07-06, pending team review)
- **Date:** 2026-07-06
- **Deciders:** team

## Context

Three repositories make up the EnorAI product:

1. **`reecejunior/enor.dev`** — the developer site (docs + interactive playground).
2. **`winston16-code/enorAi_dev_backend`** — the public API gateway that the docs
   describe: API keys, rate limits, usage metering, the documented
   `/v1/inbound/tokenize` and `/v1/outbound/validate` endpoints.
3. **`winston16-code/EnorAi-middleware-layer`** (this repo) — the real safety
   engine: Presidio-backed PHI detection + reversible tokenization, the risk
   classifier, and the deterministic cited clinical-rules engine.

The gateway shipped with **lean, self-contained stand-in engines** (regex PHI,
heuristic validation) so it could run alone. For production we want the public
API backed by the **genuine** engines in this repo — without merging the repos or
duplicating engine code into the gateway.

## Decision

Add an **internal Engine API** to this middleware — stateless endpoints that
expose the real engines to the gateway:

- `POST /engine/v1/tokenize` → `PrivacyAnalyzer` (Presidio + ZW recognizers) +
  the deterministic tokenizer. Returns the scrubbed text and the token→value map
  **inline** (the gateway persists it; the middleware stores nothing here).
- `POST /engine/v1/validate` → `RiskClassifier` + `ClinicalRulesEngine`, mapped to
  the public `passed`/`flagged` + confidence + `route_to_human` contract, plus the
  underlying verdict/tier/fired-rules for transparency.

Properties:
- **Layered architecture:** `enor.dev (frontend) → enorAi_dev_backend (gateway) →
  this Engine API (core)`. The gateway owns identity/keys/limits/usage/token
  storage; the core owns safety logic. Clear separation of concerns.
- **Service-key auth** (`X-EnorAI-Service-Key`), fail-closed if unset — the
  Engine API is service-to-service, not a public surface.
- **Stateless & content-free** here: nothing is persisted; the token map is
  handed back for the gateway to store. Consistent with this repo's audit/privacy
  invariants.
- **Off by default** (`engine_api_enabled`) because building the analyzer loads
  the spaCy model; enabled per-deployment.
- **The gateway degrades gracefully:** if the Engine API is unreachable it falls
  back to its local lean engines (fail-safe availability), preferring the real
  engine when present.

## Alternatives considered

- **Gateway imports the middleware as a library (monorepo/submodule):** rejected —
  couples deploy/versioning of two independently-owned repos and forces the heavy
  Presidio dependency into the gateway image.
- **Gateway calls the existing `/v1/chat/completions`:** rejected — that is an
  OpenAI-shaped proxy requiring an LLM + pipeline; it does not expose tokenize/
  validate as discrete operations, which is what the documented API needs.
- **Re-implement the real engines in the gateway:** rejected — duplicates and
  drifts from the source of truth (this repo).

## Consequences

- The public API is backed by the genuine engines while the two services stay
  independently deployable and owned.
- This repo gains one small stateless surface (`app/public_engine/`) reusing
  existing engines; no change to the guard pipeline or audit.
- The shared `engine_service_key` is a new secret to manage (both services).
- The end-to-end architecture and data flows are documented in
  [docs/SYSTEM_INTEGRATION.md](../SYSTEM_INTEGRATION.md).
