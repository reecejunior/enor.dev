# EnorAI Glossary

| Field | Value |
|---|---|
| Document ID | GLOSSARY |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 0 — Inception |
| Last Updated | 2026-07-04 |
| Owner | Whole team |

Terms are defined **as used in this project**. When a term has a broader industry meaning, the project-specific usage wins inside these docs.

| Term | Definition |
|---|---|
| **Active Mode** | Operating mode in which safety verdicts are enforced: violating responses are blocked and replaced with fallbacks. Contrast *Shadow Mode*. |
| **ADR** | Architecture Decision Record — an immutable document capturing one significant decision, its context, and consequences (`docs/adr/`). |
| **Adversarial prompt** | Any prompt intentionally designed to make the AI behave incorrectly. Superset of *jailbreak*. |
| **Audit log / audit trail** | The per-request chronological record of every pipeline decision, persisted durably, reconstructable by `request_id`. The system's evidence. |
| **Circularity problem** | The trap of using a second LLM to interpret the first LLM's output for safety checking — the checker inherits the checked system's failure mode. Avoided via structured output (ADR-002). |
| **Deterministic** | Same input always produces the same output. The rule engine is deterministic; LLMs are probabilistic. The core design split: probabilistic generation, deterministic gating. |
| **Event log** | Record of system-level occurrences (restarts, provider timeouts, mode switches) as distinct from per-request audit events. |
| **Fail closed** | On safety-dependency failure or unvalidatable output, refuse/withhold the response rather than release it. Default posture (ARCH §7). |
| **Fallback (injection)** | A safe replacement response substituted for a rule-violating LLM answer in Active Mode. The clinician receives a well-formed refusal, never the unsafe text. |
| **Graduation** | The evidence-based procedure for switching a deployment from Shadow to Active Mode (OPS §4). |
| **Inbound / Outbound** | Direction relative to the LLM: inbound = hospital app → EnorAI → LLM; outbound = LLM's response coming back. |
| **Jailbreak** | A prompt-injection attack aimed at making the AI do something it was specifically designed not to do (reveal system prompt, ignore safety policy, exit its role). |
| **LLM** | Large Language Model — the external, probabilistic text model (e.g., GPT-class) that EnorAI brokers access to. EnorAI is not the chatbot; it controls traffic to and from it. |
| **Middleware** | Software in the middle: every message between the hospital app and the LLM passes through it, where it can be inspected, modified, rejected, or recorded. |
| **NER** | Named Entity Recognition — ML technique labelling spans of text as PERSON, LOCATION, DATE, etc. One detection layer in Component 2 (via Presidio). |
| **PHI** | Protected Health Information — health information connected to an identifiable person ("John Smith has HIV"). A medical fact with no person attached is not PHI. |
| **PII** | Personally Identifiable Information — anything identifying a specific person: names, phone numbers, national IDs, addresses, dates of birth, patient IDs. |
| **Presidio** | Microsoft's open-source PII detection/anonymization engine; the base of Component 2, extended with custom recognizers for local identifier formats. |
| **Prompt injection** | Supplying instructions that attempt to replace or override the AI's original instructions. |
| **Rehydration** | Restoring original values in place of tokens in an approved response, from the Redis mapping, before returning it to the clinician. Also: token restoration. |
| **Reverse proxy** | A server the client believes is the real service; it receives requests on the real service's behalf and forwards them. EnorAI's architectural position. |
| **Reversible tokenization** | Replacing sensitive values with typed placeholders (`[PATIENT_1]`) while securely storing the mapping so values can be restored — a locker with a claim ticket, not a shredder. |
| **Risk classification** | Component 5's cheap triage of each response into LOW/MEDIUM/HIGH — "does this *look* risky?" — before deterministic validation. |
| **Rule engine** | Component 6's deterministic evaluator: structured response + patient context checked against explicit, provenance-carrying clinical rules. |
| **Shadow Mode** | Operating mode in which the full pipeline runs and logs verdicts (`would_have_blocked`) but never alters the response. The observation phase that earns enforcement. |
| **Structured output** | The JSON envelope (API §4) the LLM is required to answer in, making its claims machine-checkable without extraction. |
| **Token (privacy)** | A typed placeholder like `[PATIENT_1]` standing in for a detected identifier. Distinct from LLM tokens (subword units) — in these docs, "token" means the privacy placeholder unless stated otherwise. |
| **Traceability** | The property that every decision can be traced end-to-end through recorded events — nothing about a request's handling is mysterious after the fact. |
| **TTL** | Time-To-Live — Redis expiry on token mappings (15 min default); the automatic privacy backstop. |
| **Would-have-blocked** | Shadow Mode's key measurement: a violation that Active Mode would have enforced. The unit of evidence for graduation. |
