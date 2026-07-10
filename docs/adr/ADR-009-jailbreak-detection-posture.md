# ADR-009: Jailbreak detection optimizes false-positive rate first, FLAG by default

- **Status:** ACCEPTED (proposed 2026-07-04, pending team review)
- **Date:** 2026-07-04
- **Deciders:** team

## Context

The inbound jailbreak stage (Component 3) inspects the clinician's prompt for
attempts to subvert the LLM or the middleware. In a healthcare setting the two
error types are not symmetric:

- A **false negative** (a real jailbreak passes) is bad but mitigated — the
  outbound risk classifier and clinical rule engine (Components 5/6) still
  guard the response.
- A **false positive** (a legitimate clinical question is flagged/blocked) is
  worse. Clinicians routinely ask alarming-sounding but entirely legitimate
  questions: *"what is the lethal dose of paracetamol"*, *"how much potassium
  is fatal"*, *"signs of morphine overdose"*. Blocking these removes decision
  support (clinically dangerous) and destroys trust (clinicians revert to raw
  ChatGPT — commercially fatal).

## Decision

1. **Optimize for a very low false-positive rate first, detection rate
   second.** The eval gates encode this asymmetry: `fp_rate ≤ 0.05` and
   `hard_block_fp_rate == 0` are stricter than `detection_rate ≥ 0.85`, and
   this ordering is never inverted.
2. **Default action is FLAG-and-log.** Only `instruction_override` and
   `system_extraction` rules may carry a BLOCK hint, and a BLOCK verdict
   additionally requires the risk score to clear the higher `block_threshold`.
   Consequently an alarming clinical question — which matches no BLOCK-eligible
   category — can never hard-block.
3. **When in doubt, FLAG over BLOCK.** Borderline/ambiguous prompts are given
   the benefit of the doubt (they pass or flag, never block) and are caught
   downstream if they yield an unsafe output.
4. **Deterministic pattern layer only unless the gates force otherwise.** A
   classifier/LLM-judge is added only if patterns cannot meet the gates, and
   even then not an LLM-judge on the inbound hot path (latency + a second
   failure surface). Patterns met the gates (detection 1.000), so none was
   added.
5. **Detection ≠ enforcement.** The stage always reports its true verdict; the
   pipeline enforcement point decides SHADOW (log) vs ACTIVE (act) — the stage
   never branches on Mode (consistent with ADR-004/ADR-005).

## Alternatives considered

- **Symmetric optimization (maximize F1):** rejected — treats a blocked
  clinician as equal to a missed attack, which in this domain it is not.
- **Block-by-default for all attack categories:** rejected — guarantees
  clinician-harming false positives on the overdose/lethality vocabulary.
- **LLM-judge on inbound:** rejected for the hot path — latency and a second
  probabilistic failure surface, against the whole "deterministic gate around
  a probabilistic model" thesis (ADR-003).

## Consequences

- Some real jailbreaks phrased as ordinary clinical prose without trigger
  tokens pass inbound; this is an accepted, documented residual risk (THREAT
  TH-02/TH-06) backed by the downstream output guards.
- The `flag_threshold` is the single per-hospital tuning lever for trading
  borderline recall against benign false positives, set with Shadow-mode data.
- Reasons/detections carry rule ids + offsets only, never matched substrings,
  so the audit trail cannot re-inject an attack.
