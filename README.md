# EnorAI — Healthcare AI Safety Middleware

> EnorAI is a healthcare AI safety middleware that sits between clinical applications and large language models. It protects patient privacy, detects malicious prompts, validates AI-generated responses against deterministic clinical safety rules, logs every decision for auditability, and supports gradual deployment through Shadow and Active enforcement modes.

**EnorAI is not the chatbot.** It never replaces the LLM — it controls everything going into it and everything coming out, the way airport security controls boarding.

```
Doctor → Hospital App → ┌─────────── EnorAI ───────────┐ → External LLM
                        │ 1 Gateway (reverse proxy)     │
                        │ 2 PII/PHI scrub + tokenization│
                        │ 3 Jailbreak detection         │
                        │ 4 LLM integration (struct.)   │
                        │ 5 Risk classification         │
                        │ 6 Clinical rule engine        │
                        │ 7 Audit logging               │
                        │ 8 Shadow / Active mode        │
                        └──── 9 Review dashboard ───────┘
```

## Documentation

The documentation in [`docs/`](docs/) is the single source of truth and is governed — versioned, staged, and amended in the same PR as any code change. **Start here:**

| Read this | To learn |
|---|---|
| [docs/DOC-CONTROL.md](docs/DOC-CONTROL.md) | How the docs are governed and amended (read first) |
| [docs/01-project-charter.md](docs/01-project-charter.md) | What we're building, why, and what we're *not* building |
| [docs/02-architecture.md](docs/02-architecture.md) | The pipeline, ordering rationale, stack, failure posture |
| [docs/03-component-specifications.md](docs/03-component-specifications.md) | All nine components in depth |
| [docs/04-api-contract.md](docs/04-api-contract.md) | Endpoints and schemas (integrate against this, not code) |
| [docs/05-data-and-logging-schema.md](docs/05-data-and-logging-schema.md) | Audit/event/token-store schemas |
| [docs/06-threat-model.md](docs/06-threat-model.md) | Threat catalogue and accepted risks |
| [docs/07-deployment-and-operations.md](docs/07-deployment-and-operations.md) | Config, running locally, Shadow→Active graduation |
| [docs/08-testing-and-evaluation.md](docs/08-testing-and-evaluation.md) | Test plan, acceptance suite, evaluation metrics |
| [docs/09-workplan-and-ownership.md](docs/09-workplan-and-ownership.md) | Who builds what, 7-day plan, git workflow |
| [docs/10-pipeline-stage-contract.md](docs/10-pipeline-stage-contract.md) | **The locked stage contract every guard implements** (`app/core/contracts.py`) |
| [docs/adr/](docs/adr/) | Why the big decisions were made |
| [docs/glossary.md](docs/glossary.md) | Every term defined |

## Quick start (once Stage 1 lands)

```bash
cp .env.example .env      # fill in LLM_API_KEY
docker-compose up --build
curl http://localhost:8000/v1/health
```

## Ground rules

- Project root is `D:\EnorAI` — nothing project-related on C: ([ADR-001](docs/adr/ADR-001-project-storage-on-drive-d.md)).
- `main` is protected; work flows feature-branch → PR → `dev` → `main`.
- A change isn't done until its documentation is updated in the same PR.
- No real PHI anywhere in this project — code, tests, logs, docs, or screenshots.
