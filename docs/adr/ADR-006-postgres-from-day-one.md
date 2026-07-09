# ADR-006: PostgreSQL is the audit store from day one

- **Status:** ACCEPTED (proposed 2026-07-04, pending team review) — amends ARCH §4 and DATA §3 (which named SQLite for dev)
- **Date:** 2026-07-04
- **Deciders:** team

## Context

Stage 0 documents proposed "SQLite (dev) / PostgreSQL (later)" to keep dependencies light. At Phase 0 kickoff the team chose to standardize on FastAPI + **Postgres** + Docker Compose from the start. Since Docker Compose is already mandatory for Redis, Postgres adds one service line, not one ops burden — while SQLite-now-Postgres-later means migrating the audit layer mid-sprint and testing against a store we won't demo on.

## Decision

The audit/event store is **PostgreSQL 16** in all environments, provisioned by `docker-compose.yml` with its data directory bind-mounted under `D:\EnorAI\.volumes\postgres` (ADR-001). SQLAlchemy is the access layer; `AUDIT_DB_URL` is the single configuration point. SQLite is removed from the plan (unit tests mock the repository or use a throwaway Postgres; they do not use SQLite-with-different-semantics).

## Alternatives considered

- **SQLite dev → Postgres later (Stage 0 plan):** rejected — a mid-sprint storage migration is exactly the Day-6 surprise the integration-early rule exists to prevent; JSON column and concurrency semantics differ enough to matter for the audit schema.
- **JSON-lines files only:** rejected — the dashboard (C9) needs queryable, filterable storage; files would mean building a query layer by hand.

## Consequences

- One database story from first commit to demo; the dashboard queries the same engine the demo runs on.
- Local development requires Docker (already true for Redis); `docker-compose up -d postgres` is the one-liner.
- ARCH §4 and DATA headers/`§3` are amended in the same change set as this ADR (see CHANGELOG 2026-07-04).
