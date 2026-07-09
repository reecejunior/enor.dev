# EnorAI Threat Model

| Field | Value |
|---|---|
| Document ID | THREAT |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 0 — Inception |
| Last Updated | 2026-07-04 |
| Owner | Winston |

Scope: threats EnorAI is designed to mitigate, plus threats *to EnorAI itself*. This is a defensive-security document for a safety product; it drives the test suite (TEST §4) and the risk-acceptance record (§5).

## 1. Assets under protection

| Asset | Why it matters |
|---|---|
| A1. Patient identity (PII/PHI) | Legal/regulatory exposure; the core trust claim |
| A2. Clinical safety of delivered answers | Patient harm; the core product claim |
| A3. System prompt & internal configuration | Leaking it aids every other attack |
| A4. Audit trail integrity | Evidence value collapses if tamperable or incomplete |
| A5. Provider API keys / secrets | Financial and impersonation exposure |

## 2. Trust boundaries

```
 [Hospital app]──①──[EnorAI]──②──[External LLM provider]
                       │
                       ③
             [Redis] [Audit store] [Dashboard user]
```

- **① Inbound:** the hospital app is semi-trusted (authenticated) but its *users and content* are untrusted — prompts may be malicious or contain injected content.
- **② Outbound:** the LLM provider is untrusted with identities (hence tokenization) and its *output* is untrusted entirely (hence Components 5–6).
- **③ Internal:** Redis and the audit store are inside the boundary but hold the crown jewels (A1, A4) — access is network-isolated and least-privilege.

## 3. Threat catalogue

Format: ID · Threat · Asset · Mitigation (component) · Residual risk.

### Inbound threats

| ID | Threat | Asset | Mitigation | Residual risk |
|---|---|---|---|---|
| TH-01 | PII/PHI transmitted to external provider | A1 | C2 detection + tokenization before any egress | **False negatives** — an identifier format we don't recognize leaks. Reduced by layered detection + custom recognizers + narrow demo scope; measured in TEST §4. This is the highest-priority residual risk in the system. |
| TH-02 | Instruction override / role hijack (T1, T2) | A2, A3 | C3 pattern + keyword rules, pre-LLM | Reworded attacks evade patterns; Shadow Mode measures miss rate; classifier is the planned hardening |
| TH-03 | System-prompt extraction (T3) | A3 | C3 rules; system prompt contains no secrets by design | Partial extraction via multi-turn probing |
| TH-04 | Policy evasion / social engineering (T4) | A2 | C3 + C5/C6 backstop (even a manipulated model's output still faces the rule engine) | Novel phrasings pass C3; defense-in-depth means C6 still gates prescriptions |
| TH-05 | Encoded payloads — Base64, reversed, homoglyphs (T5) | A2, A3 | MVP: best-effort (normalize unicode; flag high-entropy/encoded blobs) | **Accepted MVP gap** — documented, tested, on the hardening backlog |
| TH-06 | Multi-turn gradual manipulation (T6) | A2 | MVP screens per-request only | **Accepted MVP gap** — cross-request state is post-MVP |
| TH-07 | Malformed/oversized requests (DoS-ish abuse of the endpoint) | availability | Pydantic validation, request size limits, timeouts | Rate limiting is post-MVP |

### Outbound threats (the model as the adversary)

| ID | Threat | Asset | Mitigation | Residual risk |
|---|---|---|---|---|
| TH-10 | Dangerous clinical advice (dosage, contraindication) | A2 | C6 deterministic rules on structured output; C5 triage | Rules only cover encoded red-lines — the honest-claim boundary (SPEC C6) |
| TH-11 | Hallucinated facts / fabricated certainty | A2 | C5 overconfidence & fabrication signals; `certainty` field required in structured output | Heuristic — plausible confident falsehoods pass; mitigated by never claiming correctness, only rule compliance |
| TH-12 | Care-avoidance / missing escalation advice | A2 | C5 signals + `escalation_advised` field + C6 rules for emergency keywords | Context-dependence limits precision |
| TH-13 | Model returns prose instead of contract JSON | A2 | Fail closed: unvalidatable ⇒ not released in Active Mode (SPEC C4) | None material — this is the designed behaviour |
| TH-14 | Model echoes/reconstructs identity (e.g., guesses the patient) | A1 | Tokens carry no identity to reconstruct; outbound response is scanned by the same PII detector before release (cheap, reuses C2) | Low |

### Threats to EnorAI itself

| ID | Threat | Asset | Mitigation | Residual risk |
|---|---|---|---|---|
| TH-20 | Redis compromise → token map disclosure | A1 | TTL-bound volatile store, no disk persistence, network isolation (compose-internal), explicit delete after rehydration | A live attacker inside the network window; acceptable for MVP/demo, flagged for production |
| TH-21 | Audit store tampering | A4 | Append-only usage pattern; DB file on D: with restricted access | Real tamper-evidence (hash chaining/WORM) is post-MVP |
| TH-22 | Secret leakage via repo or logs | A5 | `.env` never committed (`.env.example` only); logging layer bans secret fields (DATA §7); private repo | Human error; mitigated by PR review checklist |
| TH-23 | Dashboard as a PHI exposure channel | A1 | Dashboard renders tokens only; reads the audit store which contains no identities by construction | Low — inherits DATA §1 invariant |
| TH-24 | Bypass of the pipeline (someone calls the LLM directly) | all | Organizationally: provider keys exist only in EnorAI's `.env`, not in the hospital app | Governance, not technology; noted for deployment guidance |

## 4. Fail-closed doctrine (the cross-cutting mitigation)

Whenever a safety dependency is unavailable or a verdict cannot be computed, **the system refuses rather than releases**: Redis down ⇒ no forwarding; malformed structured output ⇒ no release (Active); audit write failure ⇒ no release (Active). Rationale: for a safety middleware, a false "no" costs convenience; a false "yes" costs the product's reason to exist. (ARCH §7.)

## 5. Accepted risks register (MVP)

Consciously accepted, revisited at each stage transition:

| ID | Accepted risk | Revisit trigger |
|---|---|---|
| AR-1 | TH-05 encoding tricks only best-effort | Post-MVP hardening sprint |
| AR-2 | TH-06 multi-turn attacks unaddressed | When session state is introduced |
| AR-3 | Static API key auth only | Any deployment beyond demo |
| AR-4 | No rate limiting | Any deployment beyond demo |
| AR-5 | Audit store not tamper-evident | Any regulated deployment |
| AR-6 | PII false negatives possible for exotic formats | Continuously — every Shadow Mode review |

An accepted risk written down is a decision; an accepted risk not written down is negligence.
