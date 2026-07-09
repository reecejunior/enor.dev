# ADR-003: Safety verdicts come from deterministic rules, not from a second LLM

- **Status:** ACCEPTED (proposed 2026-07-04, pending team review)
- **Date:** 2026-07-04
- **Deciders:** team

## Context

For both inbound screening (jailbreak detection, Component 3) and outbound validation (risk classification and clinical rules, Components 5–6), an obvious and fashionable design is "LLM-as-judge": ask another model *"is this a prompt injection?"* or *"is this response medically risky?"*. It works surprisingly well in benchmarks and is quick to build.

But EnorAI's entire pitch to hospitals is: **wrap a probabilistic system in a deterministic safety layer.** Every LLM added to the decision path adds a hallucination surface, makes verdicts non-reproducible (same input, different verdict tomorrow), and makes the audit trail explain-by-vibes instead of explain-by-rule. A judge would reasonably ask: *"your safety checker is the same kind of system you say can't be trusted?"*

## Decision

All **verdicts** — block/allow/fallback decisions — are produced by deterministic mechanisms:

- Component 3: pattern matching + keyword scoring + threshold rules.
- Component 5: weighted keyword/signal scoring with fixed thresholds.
- Component 6: explicit rules over structured data (per ADR-002).

Every verdict is explainable by naming the exact patterns, signals, or rule IDs that fired — and these are recorded in the audit event (DATA §3).

A lightweight **ML classifier may later assist scoring** (Components 3 and 5) as an additional deterministic-at-inference signal — a trained classifier with frozen weights gives reproducible outputs. A generative **LLM judge is permitted only as a non-binding, logged advisory signal in Shadow-style evaluation**, never as the decider, for the MVP and until a superseding ADR.

## Alternatives considered

- **LLM-as-judge for verdicts:** rejected — circular trust, non-reproducible, unexplainable to auditors, adds latency and cost per request.
- **Hybrid (LLM judge breaks ties):** rejected for MVP — the tie-breaking path is exactly the path that ends up deciding the contested cases, i.e., the ones auditors ask about.

## Consequences

- Verdicts are reproducible and citable: "blocked by R-017 (max dose exceeded: 500 mg > 20 mg)" — the strongest possible answer to clinicians, hospitals, and judges.
- We accept lower recall against novel/reworded attacks than a frontier-model judge would achieve; Shadow Mode measurement (ADR-004) exists to quantify that gap honestly, and the classifier path is the sanctioned hardening route.
