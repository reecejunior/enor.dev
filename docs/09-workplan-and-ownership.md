# EnorAI Workplan & Ownership

| Field | Value |
|---|---|
| Document ID | PLAN |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 0 — Inception |
| Last Updated | 2026-07-04 |
| Owner | Whole team |

## 1. Operating principle

Technical ownership is divided by **system responsibility, not titles**. No single technical authority; the system is assembled through clear module ownership plus shared integration review. Scope discipline is absolute: the first build is a *narrow but complete* middleware chain — a working end-to-end safety path beats polished fragments.

## 2. Ownership matrix

| Member | Primary responsibility | Concrete deliverables | Modules |
|---|---|---|---|
| **Tinavo** | Middleware backbone & infrastructure | FastAPI app skeleton; API routes; LLM forwarding client; Redis connection layer; Dockerized local run; config & runtime setup; integration-ready middleware shell | `app/main.py`, `app/api/`, `app/llm/`, `app/core/` (config), `app/audit/` (store), Docker |
| **Tanatswa** | Orchestration & system assembly | Pipeline orchestration; mode handling; response transformation; fallback injection flow; end-to-end lifecycle controller; demo use-case wiring | pipeline controller, `app/core/` (mode manager), fallback flow in `app/outbound/` |
| **Winston** | Detection logic, safety intelligence & evaluation | Presidio integration; custom recognizers; jailbreak detection; response risk checks; clinical safety rules; evaluation scripts; baseline-vs-protected comparison | `app/inbound/`, `app/outbound/` (rules & risk), `scripts/evaluate.py`, `app/dashboard/` |

Documentation ownership per document: [DOC-CONTROL §2](DOC-CONTROL.md).

## 3. Shared technical decisions (all three must review)

1. API contract shape & schema consistency ([API](04-api-contract.md))
2. Prompt and response format, incl. the structured-output envelope (API §4)
3. Fallback policy behaviour (SPEC C6)
4. Shadow vs Active behaviour (SPEC C8)
5. Logging schema & audit event fields ([DATA](05-data-and-logging-schema.md))
6. Final demo acceptance criteria ([TEST §3](08-testing-and-evaluation.md))

These are locked at the stage noted in each document; changes thereafter require an ADR reviewed by all three.

## 4. Delivery plan (7 days, hard deadline)

Stages are gated by exit criteria (DOC-CONTROL §5); the day mapping is the schedule pressure, not the gate.

| Day | Stage | Technical targets |
|---|---|---|
| 1 | 1 — Skeleton | Private GitHub repo; repo structure; FastAPI skeleton; request/response schemas; one LLM provider connected |
| 2 | 2 — Privacy | Presidio integrated; reversible token replacement; Redis connected; **token round-trip verified** |
| 3 | 3 — Inbound security | Jailbreak rules; inbound pipeline wired into proxy endpoint; structured logging started |
| 4 | 4 — Outbound safety | Response checks; first deterministic clinical rules; fallback replacement logic |
| 5 | 5 — Modes & audit | Shadow/Active switching; durable audit store; evaluation script |
| 6 | 6 — Integration | Full integration testing; token-restoration bug fixes; rule tuning; end-to-end demo flow |
| 7 | 7 — Freeze | **Feature freeze**; stabilize one reliable run path; generate sample logs; verify demo runs without manual patching |

Integration happens **by Day 3–4, not at the end** — "modules work separately but fail together" is a named project-killing risk (CHARTER §8). Anything not in this table is a luxury and is cut.

## 5. Git workflow

- **One private repository.** Multiple repos this early = coordination overhead + broken interfaces.
- `main` is protected — no direct pushes, ever. `dev` is the integration branch.
- Feature branches, one per feature area: `feature/inbound-pii`, `feature/jailbreak-detection`, `feature/llm-proxy`, `feature/outbound-safety`, `feature/audit-logging`, `feature/shadow-mode`, `feature/dashboard`.
- Every PR: scoped to one feature area, clean commits, locally tested, **reviewed by ≥1 of the other two members** before merging to `dev`. Reviewers also enforce DOC-CONTROL §4 (docs travel with code).
- `dev` merges to `main` only when the full demo flow is stable and reproducible.
- Commit prefixes: `feat:` `fix:` `refactor:` `test:` `docs:`.

## 6. Definition of credible (the final bar)

The build is credible when it proves five things reliably:

1. Sensitive data can be scrubbed.
2. Unsafe prompts can be flagged.
3. Risky outputs can be intercepted.
4. Decisions can be logged.
5. The system operates in both Shadow and Active Mode.

If those five work, the technical build stands. If they don't, we do not pretend the system is complete.
