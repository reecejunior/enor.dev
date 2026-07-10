# EnorAI System Architecture

| Field | Value |
|---|---|
| Document ID | ARCH |
| Version | 1.2.0 |
| Status | ACTIVE |
| Stage | 1 — Skeleton |
| Last Updated | 2026-07-04 |
| Owner | Tanatswa |

---

## 1. Architectural Position

EnorAI is a **transparent reverse proxy**. The hospital application is configured to call EnorAI's endpoint instead of the LLM provider's endpoint. From the application's point of view nothing changed; in reality, every byte in both directions traverses a safety pipeline.

```
WITHOUT EnorAI                      WITH EnorAI
──────────────                      ───────────
Doctor                              Doctor
  │                                   │
  ▼                                   ▼
Hospital App ──────► LLM           Hospital App
                                      │
                                      ▼
                              ┌───────────────┐
                              │    EnorAI     │   ◄── every request,
                              └───────────────┘       every response
                                      │
                                      ▼
                                External LLM
```

Two consequences of this position drive the whole design:

1. **Zero integration cost for the hospital.** No hospital software changes; only a base-URL change. This is the adoption story.
2. **Nothing can bypass the pipeline.** Privacy, security, validation, and audit are enforced at the only gate, not scattered through client code.

## 2. The Request/Response Pipeline

The eleven-step operating sequence below is the technical heart of the system. **It must remain stable throughout development** — components may improve internally, but the order and the interfaces between steps are locked (changes require an ADR).

```
 Hospital App
      │  (1) Inbound request received
      ▼
┌─────────────────────────── EnorAI ───────────────────────────┐
│                                                              │
│  (2) PII/PHI detection            [Component 2]  ──► log     │
│  (3) Reversible tokenization      [Component 2]  ──► log     │
│           │  mappings ──► Redis (TTL)                        │
│  (4) Jailbreak screening          [Component 3]  ──► log     │
│           │  block / sanitize / shadow-log                   │
│  (5) Route scrubbed prompt to LLM [Component 4]  ──► log     │
│           ▼                                                  │
│      External LLM  (sees tokens, never identities)           │
│           ▼                                                  │
│  (6) Response interception        [Component 4]  ──► log     │
│  (7) Risk classification (triage) [Component 5]  ──► log     │
│  (8) Deterministic rule check     [Component 6]  ──► log     │
│           │  pass ──────────────────────┐                    │
│           │  fail ► mode check [Comp 8] │                    │
│           │     Shadow: log-only, pass through               │
│           │     Active: block + inject fallback              │
│  (9) Token restoration (rehydrate from Redis)     ──► log    │
│ (10) Audit event persisted        [Component 7]              │
│                                                              │
└──────────────────────────────────────────────────────────────┘
      │  (11) Safe response returned
      ▼
 Hospital App                        Dashboard [Component 9]
                                     reads the audit store —
                                     beside the pipeline, never in it
```

### Ordering rationale (why this order and no other)

- **Privacy before everything (steps 2–3 first).** The moment a prompt leaves EnorAI it is unrecoverable. Identity must be stripped before the jailbreak detector, the LLM, or any log sees the text — even our own components should minimize raw-PHI exposure.
- **Security before the LLM call (step 4 before 5).** Rejecting a malicious prompt *after* the model has read it is too late; the attack has already reached the model. Detection happens at the gate, like airport security.
- **Triage before deep validation (step 7 before 8).** Risk classification is a cheap smoke detector that lets the majority of benign responses pass quickly and routes the suspicious minority to closer scrutiny. It classifies; it does not diagnose.
- **Rules before restoration (step 8 before 9).** The rule engine operates on the tokenized response; real identifiers are only rehydrated once the response has been approved (or replaced), inside the secure boundary.
- **Dashboard beside, not inside (Component 9).** The operational interface observes the audit store; it never touches the request path. Business logic and observability stay separate.

## 3. Component Topology

```
enorai/
  app/
    main.py           # FastAPI entry point
    api/              # routes, Pydantic schemas, the proxy endpoint      [C1]
    core/             # config, logging setup, mode manager               [C1, C8]
    inbound/          # pii_detector, tokenization, jailbreak checks      [C2, C3]
    outbound/         # risk checks, clinical rules, fallback engine      [C5, C6]
    llm/              # provider client and request mapping               [C4]
    audit/            # models, repository, audit logger                  [C7]
    dashboard/        # internal review view                              [C9]
  tests/              # inbound, outbound, proxy flow, shadow mode
  scripts/            # local run, seeding, evaluation
  docs/               # this documentation set
```

Module boundaries mirror component boundaries deliberately: each of the nine components has exactly one home in the tree, one owner, and one section in [03-component-specifications.md](03-component-specifications.md).

## 4. Technology Stack

| Concern | Choice | Why (short) |
|---|---|---|
| API framework | FastAPI + Pydantic + httpx | Async proxying, schema validation at the boundary, OpenAPI for free |
| PII/PHI detection | Microsoft Presidio + custom recognizers | Production-grade NER/pattern engine; extensible for local identifier formats |
| Token store | Redis with TTL | Reversible mappings must be fast, short-lived, and auto-expiring — exactly Redis's model |
| Jailbreak detection | Rule-based first; optional lightweight classifier later | Deterministic, explainable, no added hallucination surface (see ADR-003) |
| Outbound safety | Deterministic rule engine + lightweight scoring | The differentiator must be deterministic; ML assists triage only |
| Audit persistence | PostgreSQL 16 (all environments, via Compose), structured JSON logs | Durable, queryable evidence; one database story from first commit to demo ([ADR-006](adr/ADR-006-postgres-from-day-one.md)) |
| Dashboard | Streamlit or minimal FastAPI admin view | Read-only observer; hours not days to build |
| Packaging | Docker + docker-compose + `.env` | One-command reproducible environment for a 3-person team |

## 5. Key Architectural Decisions (summary — full reasoning in ADRs)

| ADR | Decision |
|---|---|
| [ADR-001](adr/ADR-001-project-storage-on-drive-d.md) | All project storage lives on drive D: (`D:\EnorAI`) |
| [ADR-002](adr/ADR-002-structured-llm-output.md) | The LLM is required to answer in structured JSON; the rule engine never parses free prose |
| [ADR-003](adr/ADR-003-deterministic-checks-over-llm-judges.md) | Safety verdicts come from deterministic rules, not from a second LLM |
| [ADR-004](adr/ADR-004-shadow-mode-before-active-mode.md) | Every deployment starts in Shadow Mode; Active Mode is earned with measured evidence |
| [ADR-005](adr/ADR-005-uniform-pipeline-stage-contract.md) | All guards implement one uniform stage contract; the runner is the single enforcement point |
| [ADR-006](adr/ADR-006-postgres-from-day-one.md) | PostgreSQL is the audit store from day one (supersedes the SQLite-dev plan) |
| [ADR-007](adr/ADR-007-openai-compatible-proxy-surface.md) | The public proxy surface is the OpenAI chat-completions wire format (drop-in adoption) |

Every guard component plugs into the pipeline through the **stage contract** — `PipelineContext` in, `StageResult` out, enforcement only in the runner. Normative spec: [docs/10-pipeline-stage-contract.md](10-pipeline-stage-contract.md); implementation: `app/core/contracts.py`.

### The circularity problem and why ADR-002 matters

The hardest technical problem in EnorAI: to check "Amoxicillin 500 mg twice daily" against a dosage rule, the engine needs `{drug, dose, frequency}` as data, not prose. Extracting that with a second LLM would make the *safety checker* depend on another probabilistic system — the exact failure mode we exist to prevent. Therefore the LLM integration (Component 4) **requires structured JSON output** from the model. No extraction step, no circularity.

### Trust model

```
        probabilistic                    deterministic
   ┌──────────────────┐            ┌──────────────────────┐
   │   External LLM   │──proposes──►  Clinical Rule Engine │──approves/rejects──► clinician
   │ (junior doctor)  │            │ (senior consultant)   │
   └──────────────────┘            └──────────────────────┘
```

The LLM proposes; the rules dispose. GPT is treated as an untrusted, brilliant junior — nothing it says reaches a clinician unverified.

## 6. Data at Rest and In Motion

| Data | Where | Protection |
|---|---|---|
| Raw prompt (with PHI) | In memory only, inside EnorAI, for the milliseconds before tokenization | Never persisted raw; never leaves the process |
| Token ↔ identity mappings | Redis | TTL-bound (short-lived); network-isolated; never logged |
| Scrubbed prompt / tokenized response | Sent to LLM; stored in audit log | Contains tokens (`[PATIENT_001]`), not identities |
| Audit events | SQLite/PostgreSQL | Tokens only; hashes for raw-text references; see [05-data-and-logging-schema.md](05-data-and-logging-schema.md) |
| API keys / secrets | `.env`, never committed | `.env.example` documents shape without values |

The invariant, stated once and enforced everywhere: **real patient identity never crosses the EnorAI boundary outward, and never lands in durable storage.**

## 7. Failure Posture

| Failure | Behaviour |
|---|---|
| Redis unavailable | Fail closed: no tokenization possible ⇒ no request forwarded. Privacy is never traded for availability. |
| LLM provider timeout/error | Return a structured error to the app; log the event; never retry with a de-tokenized prompt |
| Rule engine error (bug/exception) | Fail closed in Active Mode (inject fallback); log loudly in Shadow Mode |
| Audit store write failure | Block the response in Active Mode — an unauditable decision is an invalid decision in this domain |

"Fail closed" is the default posture for a safety system: when in doubt, don't release the response.
