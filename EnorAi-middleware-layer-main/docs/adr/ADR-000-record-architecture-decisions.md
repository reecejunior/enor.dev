# ADR-000: Record Architecture Decisions

- **Status:** ACTIVE (process definition)
- **Date:** 2026-07-04
- **Deciders:** Tinavo, Tanatswa, Winston

## Context

Three people building a safety-critical system in seven days will make dozens of consequential decisions quickly. Six months from now — or next Friday in front of judges — "why did we do it this way?" must have a written answer. Decisions that live in chat threads and memories get re-litigated, contradicted, or silently reversed.

## Decision

We record every architecturally significant decision as an ADR in `docs/adr/`, numbered sequentially. "Architecturally significant" = changes an interface, a technology choice, a security posture, the pipeline order, or anything on the shared-decision list (PLAN §3).

Rules:
1. One decision per ADR.
2. An ADR is ACCEPTED when the two non-authors have reviewed it.
3. **ACCEPTED ADRs are immutable.** Reversal = a new ADR that supersedes the old; the old one is marked `SUPERSEDED BY ADR-NNN`. History of *why* is never destroyed.

## Template

```markdown
# ADR-NNN: <decision as a short imperative sentence>

- **Status:** PROPOSED | ACCEPTED | SUPERSEDED BY ADR-NNN
- **Date:** YYYY-MM-DD
- **Deciders:** <names>

## Context
<the forces at play: the problem, the constraints, what happens if we do nothing>

## Decision
<what we will do, stated plainly in the active voice>

## Alternatives considered
<each rejected option and the one-sentence reason it lost>

## Consequences
<what becomes easier, what becomes harder, what we are now committed to>
```

## Consequences

Small ongoing writing cost per decision; in exchange, decisions become durable, reviewable, and safe from relitigating. New contributors (and judges) can reconstruct the project's reasoning from the record.
