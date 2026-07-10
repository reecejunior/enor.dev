# EnorAI Project Charter

| Field | Value |
|---|---|
| Document ID | CHARTER |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 0 — Inception |
| Last Updated | 2026-07-04 |
| Owner | Whole team (Tinavo, Tanatswa, Winston) |

---

## 1. One-Sentence Definition

> **EnorAI is a healthcare AI safety middleware that sits between clinical applications and large language models. It protects patient privacy, detects malicious prompts, validates AI-generated responses against deterministic clinical safety rules, logs every decision for auditability, and supports gradual deployment through Shadow and Active enforcement modes.**

Every component, line of code, and design decision in this project must serve that sentence.

## 2. The Problem

Hospitals increasingly embed LLM assistants into clinical workflows. The naive integration — application talks directly to the model — creates five concrete hazards:

1. **Privacy breach.** Patient names, IDs, and medical records leave the hospital's secure environment and are transmitted to an external cloud provider. In most jurisdictions this is unlawful without strict safeguards.
2. **Prompt attacks.** Users (or injected content) can manipulate the model into ignoring its instructions, revealing its system prompt, or behaving outside its clinical role.
3. **Unsafe medical output.** LLMs are probabilistic text predictors, not verified clinical systems. They can hallucinate approvals, recommend dangerous dosages, or state uncertain diagnoses with false confidence.
4. **No auditability.** When something goes wrong, there is no evidence trail to reconstruct what was asked, what the model answered, and why the answer was released.
5. **All-or-nothing deployment.** Hospitals cannot adopt a system that starts blocking clinicians on day one with unproven rules; there is no safe on-ramp.

## 3. The Solution Approach

EnorAI is a **reverse proxy**: the hospital application is pointed at EnorAI instead of at the LLM provider. It believes it is talking to the model; in reality every request and every response passes through a controlled safety pipeline. Nothing bypasses it.

The design philosophy, in one line:

> **Let the probabilistic LLM generate; let deterministic rules decide what is allowed.**

EnorAI does not replace the LLM and does not replace clinical judgment. It wraps a probabilistic system in a deterministic safety layer — the same input to the rule engine always yields the same verdict, which is what healthcare, regulators, and auditors require.

## 4. Scope — The Nine MVP Components

| # | Component | Core question it answers |
|---|---|---|
| 1 | Middleware API & Reverse Proxy | Does every request pass through one controlled entry point? |
| 2 | Inbound PII/PHI Detection + Reversible Tokenization | Is patient identity protected before anything leaves the hospital? |
| 3 | Inbound Jailbreak & Adversarial Prompt Detection | Is the user trying to manipulate the AI? |
| 4 | External LLM Provider Integration | How do we communicate with the model safely and reliably? |
| 5 | Outbound Response Risk Classification | Does the AI's answer *look* risky? (triage) |
| 6 | Deterministic Clinical Safety Rules & Fallback Injection | Does the answer *violate* explicit clinical rules? (verdict) |
| 7 | Audit Logging & Event Persistence | Can we prove exactly what happened? |
| 8 | Shadow Mode / Active Mode Switching | Should we observe or enforce? |
| 9 | Minimal Internal Review Dashboard / Log View | Can humans monitor, investigate, and improve the system? |

Component 6 is the **differentiator**. Proxies, PII masking, injection detection, and logging exist in many products; validating responses against explicit, evidence-based clinical constraints — and replacing violations with safe fallbacks — is what turns EnorAI from an AI gateway into a healthcare safety platform.

## 5. Explicit Non-Goals

Writing down what we will **not** do is as important as the scope. The MVP does **not**:

- **Replace clinical judgment or guarantee medically correct answers.** EnorAI guarantees that responses are checked against the rules we encoded, that violations are blocked or replaced, and that the chance of unsafe output reaching users is reduced. It cannot certify that every approved answer is medically optimal — medicine is too broad for any rule set. We never claim otherwise, to users, judges, or customers.
- **Act as the chatbot.** EnorAI never generates medical advice; it only controls traffic to and from the model that does.
- **Ship enterprise features.** Role-based access control, alerting, analytics exports, multi-tenant support, and high-availability deployment are post-MVP.
- **Cover all of medicine.** The rule engine launches with a deliberately narrow clinical scope — a small set of explicit red-line rules we can defend — rather than shallow coverage of everything.
- **Encrypt-and-forget.** Tokenization is reversible by design; deletion or encryption of identifiers would destroy the clinical usefulness of the response round-trip (see SPEC §Component 2).

## 6. Success Criteria (Definition of Done for the MVP)

The MVP is done when all of the following are demonstrably true, end to end, without manual intervention:

1. The middleware endpoint receives a request successfully.
2. Sensitive entities are scrubbed before the LLM call.
3. Token mappings are stored and restored correctly (verified round-trip).
4. At least one jailbreak case is caught.
5. The scrubbed prompt is forwarded to the external LLM successfully.
6. The LLM response is intercepted before release.
7. At least one risky clinical response is detected.
8. Fallback/block logic works in Active Mode.
9. Audit log events are written correctly.
10. Shadow Mode works correctly (logs "would have blocked" without altering output).
11. The complete demo path runs end to end.

Detailed acceptance tests per criterion: [08-testing-and-evaluation.md](08-testing-and-evaluation.md).

## 7. Team & Delivery Constraint

Three-person team with module ownership (details in [09-workplan-and-ownership.md](09-workplan-and-ownership.md)):

- **Tinavo** — middleware backbone & infrastructure (FastAPI shell, LLM client, Redis, Docker, config).
- **Tanatswa** — orchestration & assembly (pipeline lifecycle, mode handling, fallback flow, demo wiring).
- **Winston** — detection & safety intelligence (Presidio recognizers, jailbreak detection, risk checks, clinical rules, evaluation).

Hard delivery deadline: **7 working days** from build start. Anything outside the nine components is a luxury and is cut.

## 8. Top Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Presidio misses local (Zimbabwean) identifiers | Privacy protection unreliable — undermines the core value claim | Custom recognizers early; narrow demo scope to entities detected consistently |
| Clinical rules too broad | Excessive false positives; clinicians lose trust | Narrow clinical scope; few explicit red-line rules; Shadow Mode measurement before enforcement |
| Token restoration breaks context | Final output confusing or wrong | Aggressive round-trip testing; log full token lifecycle |
| Modules work alone, fail together | Integration failure kills the demo | Interface contracts locked at Stage 1; integrate by Stage 3–4, not at the end |
| Scope creep | Fragments instead of a working chain | This charter's §5; ruthless cutting; PLAN owns the cut list |

Full threat analysis (security, not project risk): [06-threat-model.md](06-threat-model.md).
