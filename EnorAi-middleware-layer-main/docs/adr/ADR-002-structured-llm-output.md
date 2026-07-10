# ADR-002: The LLM must return structured JSON; the rule engine never parses prose

- **Status:** ACCEPTED (proposed 2026-07-04, pending team review)
- **Date:** 2026-07-04
- **Deciders:** team

## Context

Component 6 must check concrete clinical facts — drug, dose, frequency — against deterministic rules. But an LLM naturally answers in prose: *"I would cautiously recommend starting amoxicillin at 500 milligrams twice per day…"*. Rules cannot evaluate English; they need `{drug: "Amoxicillin", dose: "500 mg", frequency: "BID"}`.

Extracting structure from prose reintroduces the problem we exist to solve: if a second LLM does the extraction, the *safety checker's input* now depends on a probabilistic system that can misread the first model — the **circularity problem**. A regex/heuristic extractor is deterministic but brittle against the infinite variety of prose.

## Decision

Component 4 instructs the model (via system prompt and, where the provider supports it, native structured-output/JSON mode) to respond **only** in the JSON envelope defined in [API §4](../04-api-contract.md): `answer_text` for the human, `recommendations[]` (drug/dose/frequency), `certainty`, and `escalation_advised` for the machines.

- The rule engine consumes `recommendations[]` and patient context. It never sees prose.
- A response that is not valid JSON, or that omits required structure, is **unvalidatable and fails closed** in Active Mode: the clinician gets the fallback, and the event is logged.

## Alternatives considered

- **Second LLM as extractor:** rejected — circularity; the checker inherits the hallucination surface of the thing being checked.
- **Deterministic prose parser (regex/grammar):** rejected as primary — unbounded input variety makes silent extraction errors likely, and a silent extraction error becomes a silent safety failure.
- **No extraction; keyword rules over prose:** rejected — reduces Component 6 to Component 5 (heuristics), forfeiting the product's differentiator: provable rule verdicts over facts.

## Consequences

- Rule checking becomes simple, fast, and provably deterministic — the demo can show the same response evaluated identically every time.
- We take a dependency on the model's instruction-following for format. Failure mode is safe (fail closed) but costs availability if frequent; mitigation is provider-native JSON modes plus a format-retry (retry the *format*, never alter the scrubbed content).
- The envelope schema is contract-locked (API §5); evolving it is a MAJOR change requiring a superseding ADR.
