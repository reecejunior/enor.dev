# EnorAI Documentation Control & Governance

| Field | Value |
|---|---|
| Document ID | DOC-CONTROL |
| Version | 1.1.0 |
| Status | ACTIVE |
| Stage | 1 — Skeleton |
| Last Updated | 2026-07-04 |
| Owner | Whole team (Tinavo, Tanatswa, Winston) |

---

## 1. Purpose

This document defines **how the EnorAI documentation set is created, amended, versioned, and kept truthful**. Documentation that is allowed to drift from the code is worse than no documentation — it actively misleads. Every rule below exists to prevent that.

**The single governing principle:**

> If the system changes, the documentation changes **in the same unit of work**. A feature is not "done" until its documentation is updated. No exceptions.

## 2. The Document Map

All project documentation lives in `docs/` at the repository root. This is the single source of truth. No design decisions live only in chat messages, Word documents, or people's heads.

| ID | File | Purpose | Primary Owner |
|---|---|---|---|
| DOC-CONTROL | `DOC-CONTROL.md` | This document — governance rules | Team |
| CHARTER | `01-project-charter.md` | What we are building, why, and what we are NOT building | Team |
| ARCH | `02-architecture.md` | System architecture, pipeline, data flow | Tanatswa |
| SPEC | `03-component-specifications.md` | Detailed specification of all nine components | Winston |
| API | `04-api-contract.md` | Endpoints, request/response schemas, error codes | Tinavo |
| DATA | `05-data-and-logging-schema.md` | Audit log schema, token store schema, retention rules | Tinavo |
| THREAT | `06-threat-model.md` | Attack surface, threat catalogue, mitigations | Winston |
| OPS | `07-deployment-and-operations.md` | Configuration, Docker, Shadow→Active rollout procedure | Tinavo |
| TEST | `08-testing-and-evaluation.md` | Test strategy, evaluation metrics, Definition of Done | Winston |
| PLAN | `09-workplan-and-ownership.md` | Team responsibilities, delivery timeline, git workflow | Team |
| CONTRACT | `10-pipeline-stage-contract.md` | The pipeline stage interface every guard implements (LOCKED; code: `app/core/contracts.py`) | Tanatswa |
| P5-REPORT | `phase5_report.md` | Phase 5 clinical rules engine results, rulebook, limitations | Winston |
| CLINICAL-REVIEW | `CLINICAL_REVIEW.md` | Clinical rulebook sign-off register + governance posture | Winston |
| P6-REPORT | `phase6_report.md` | Phase 6 mode switch + parity proof results | Winston/Tanatswa |
| P6-LEAKAGE-AUDIT | `phase6_mode_leakage_audit.md` | Mode-leakage audit (single-enforcement-point evidence) | Winston/Tanatswa |
| P7-REPORT | `phase7_report.md` | Phase 7 review dashboard results | Winston/Tinavo |
| P7-AUDIT-FIELDS | `phase7_audit_fields_used.md` | Audit fields the dashboard consumes (+ gap resolved) | Winston/Tinavo |
| P8-REPORT | `phase8_report.md` | Phase 8 hardening: fail-closed, load, secrets, review loop | Winston/Tinavo |
| P8-FAILURE-MODES | `phase8_failure_modes.md` | Failure-mode inventory + intended safe behaviour | Winston/Tinavo |
| P8-LATENCY | `phase8_latency_budget.md` | Measured latency budget + capacity ceiling | Winston/Tinavo |
| P8-SECRETS | `phase8_secrets.md` | Secrets + encryption-at-rest handling | Tinavo |
| P8-REVIEW-RITUAL | `phase8_review_ritual.md` | Weekly shadow-log review runbook | Team |
| SYS-INTEGRATION | `SYSTEM_INTEGRATION.md` | How the three product repos connect (gateway → engine) | Team |
| GLOSSARY | `glossary.md` | Definitions of all domain and technical terms | Team |
| CHANGELOG | `CHANGELOG.md` | Chronological record of every documentation change | Team |
| ADR-NNN | `adr/ADR-NNN-*.md` | Architecture Decision Records (immutable once accepted) | Author of decision |

Source material (the original Word documents this project was specified from) is archived read-only in `docs/source_material/`. It is **historical reference, not living documentation** — never amend it; amend the docs above instead.

## 3. Document Control Header

Every document carries the header block shown at the top of this file. Rules:

- **Version** uses semantic versioning:
  - **MAJOR** (2.0.0): a change that invalidates decisions readers may have acted on (e.g., API contract redesign, pipeline reordering).
  - **MINOR** (1.1.0): new content — a new section, a new rule, a new endpoint.
  - **PATCH** (1.0.1): corrections and clarifications that do not change meaning.
- **Status** is one of:
  - `DRAFT` — under construction, do not build against it.
  - `ACTIVE` — the current truth; build against it.
  - `SUPERSEDED` — replaced; header must name the replacement.
- **Stage** records which project stage the document was last verified against (see §5).

## 4. Amendment Procedure

Any amendment to the system — code, architecture, scope, schema, rules — follows this sequence:

1. **Decide.** If the change is an architecturally significant decision (changes an interface, a technology choice, a security posture, or the pipeline order), write an ADR first (see §6).
2. **Amend the affected documents.** Update content, bump the version, update `Last Updated` and `Stage` in the header.
3. **Record.** Add one line to `CHANGELOG.md`: date, document ID, new version, one-sentence summary, author.
4. **Ship together.** The doc change travels in the same pull request as the code change. Reviewers must reject PRs that change behaviour without changing documentation.

Small rule of thumb for reviewers: *"Could a new team member, reading only `docs/`, correctly predict what this PR's code does?"* If not, the docs are incomplete.

## 5. Stage Model

The project moves through numbered stages. Each stage has an entry in `CHANGELOG.md` when it opens and closes, and every document's header records the stage it was last verified against. **At each stage transition, every ACTIVE document gets a 15-minute review pass** — either it is still true (bump `Stage` in the header) or it is amended.

| Stage | Name | Exit Criterion |
|---|---|---|
| 0 | Inception | Documentation suite v1 approved by all three members |
| 1 | Skeleton | FastAPI gateway runs; schemas defined; one LLM provider connected |
| 2 | Privacy Layer | Presidio + tokenization round-trip verified through Redis |
| 3 | Inbound Security | Jailbreak detection wired into the proxy path; structured logging live |
| 4 | Outbound Safety | Risk classification + first clinical rules + fallback injection working |
| 5 | Operating Modes | Shadow/Active switching + durable audit persistence + evaluation script |
| 6 | Integration | Full end-to-end demo path passes without manual intervention |
| 7 | Freeze | Features frozen; demo path stable; sample logs generated |

These stages map onto the Day 1–7 delivery plan in [09-workplan-and-ownership.md](09-workplan-and-ownership.md), but stages are gated by *exit criteria*, not by calendar days.

## 6. Architecture Decision Records (ADRs)

An ADR captures **one decision, its context, and its consequences** at the moment it was made. ADRs live in `docs/adr/`, numbered sequentially.

- ADRs are **immutable once ACCEPTED**. If a decision is reversed, write a new ADR that supersedes the old one; mark the old one `SUPERSEDED BY ADR-NNN`. This preserves the history of *why* — the most valuable and most commonly lost engineering knowledge.
- Template: `adr/ADR-000-record-architecture-decisions.md` defines the format.
- Anyone on the team may write an ADR; it becomes ACCEPTED when the other two members have reviewed it.

## 7. Writing Standards

- **Write for the reader who arrives cold.** Assume a competent engineer who has never seen this project. Define terms on first use or link to the glossary.
- **State facts, not aspirations.** "The token store uses Redis with a 15-minute TTL" only after it does. Planned behaviour is written in the future tense and flagged `PLANNED`.
- **Every schema, rule, and threshold appears in exactly one document.** Other documents link to it. Duplication is how contradictions are born.
- **No raw PHI/PII ever appears in documentation, examples, logs, or screenshots** — use the same tokens the system uses (`[PATIENT_001]`). The documentation must meet the privacy standard the product sells.

## 8. Storage Policy

All project artifacts — repository, documentation, databases, Docker volumes, evaluation datasets, logs — live on drive **D:** under `D:\EnorAI`. Drive C: is near capacity and must not accumulate project data. See [ADR-001](adr/ADR-001-project-storage-on-drive-d.md).

---

*Amendments to this document itself follow §4 like any other.*
