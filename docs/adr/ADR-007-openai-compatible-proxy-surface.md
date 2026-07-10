# ADR-007: The public proxy surface is the OpenAI chat-completions wire format

- **Status:** ACCEPTED (proposed 2026-07-04, pending team review) — supersedes the custom `/v1/chat` envelope of API 1.0.0 §2
- **Date:** 2026-07-04
- **Deciders:** team

## Context

The adoption story in the charter is "zero integration cost: change one base URL" (ARCH §1). API 1.0.0 proposed a custom `/v1/chat` request envelope — but a custom envelope means every hospital application must be *modified* to talk to EnorAI, which contradicts the story. Hospital-facing AI applications overwhelmingly speak the OpenAI chat-completions format already; if EnorAI accepts exactly that format, any existing OpenAI-compatible client becomes a customer by reconfiguration alone. That is also the strongest possible demo: point an unmodified client at our URL and it just works.

## Decision

1. The public proxy endpoint is **`POST /v1/chat/completions`**, accepting and returning the OpenAI chat-completions wire format. Unknown request fields are forwarded untouched (`extra="allow"` pass-through); the upstream response body is returned unmodified. EnorAI's presence is visible only in the `X-EnorAI-Request-Id` response header (and, later, in safety substitutions).
2. The custom `/v1/chat` envelope is **removed** (never shipped; superseded before implementation). Its `context.patient` concept — structured clinical facts for the rule engine — will be carried as an optional vendor extension field on the completions request when Component 6 needs it (design due at Stage 4, tracked in API §4 notes).
3. Streaming (`stream: true`) is rejected with 400 until genuinely supported — a safety middleware that validates responses cannot honestly stream tokens it has not yet checked.
4. `/v1/health` and `/v1/mode` remain EnorAI-native operational endpoints.

## Alternatives considered

- **Custom envelope (API 1.0.0):** rejected — forces client modification; kills the drop-in story and the demo.
- **Support both surfaces:** rejected for MVP — two public contracts to test, document, and secure, with no additional demo value.
- **Stream pass-through now:** rejected — outbound validation (C5/C6) requires the complete response; streaming would bypass the product's core promise. Post-MVP option: buffer-then-release or chunk-level validation.

## Consequences

- Any OpenAI SDK/client works unmodified: `base_url = "http://enorai-host/v1"`. Drop-in proxy demo achieved (verified 2026-07-04 end-to-end).
- We inherit the OpenAI format's evolution; pass-through of unknown fields makes us tolerant of client-side novelty by default.
- The Stage 4 design must decide how patient context reaches the rule engine within this wire format (vendor extension field vs. side channel) — flagged as an open contract question for API §4.
