# ADR-001: All project storage lives on drive D:

- **Status:** ACCEPTED (proposed 2026-07-04, pending team review)
- **Date:** 2026-07-04
- **Deciders:** Winston (initiated); Tinavo, Tanatswa (to confirm)

## Context

The development machine's C: drive has ~8 GB free against 485 GB used; D: has ~385 GB free. This project will accumulate a git repository, Python environments, Docker images and volumes, Redis data, an audit database, evaluation datasets, and logs. Docker images alone can consume tens of gigabytes. Filling C: degrades or halts the whole machine (Windows needs C: headroom for paging and updates), which mid-sprint would be a project-stopping event.

## Decision

The project root is **`D:\EnorAI`**. Everything project-related lives under it:

- Repository (code + docs): `D:\EnorAI`
- Docker bind-mounted volumes: `D:\EnorAI\.volumes\`
- Datasets and generated logs: `D:\EnorAI\data\`, `D:\EnorAI\logs\`
- Docker Desktop's disk image is verified/moved to D: (Settings → Resources).

Nothing project-related is written to C:. Temporary scratch during a work session is acceptable only if deleted in the same session.

## Alternatives considered

- **Stay on C: (Desktop folder):** rejected — 8 GB is below the floor for one Docker workflow, let alone a week of them.
- **Split (code on C:, data on D:):** rejected — split roots guarantee someone writes big artifacts to the wrong side; one root is one rule.

## Consequences

- One directory to back up; one rule to remember.
- The original project materials on the Desktop (`c:\...\models_apps\enrolAi\*.docx`) were **copied** to `D:\EnorAI\docs\source_material\` and remain archived there read-only; the Desktop copies may be deleted at the team's discretion.
- All tooling (IDE workspaces, terminals, compose files) must be opened against `D:\EnorAI`.
