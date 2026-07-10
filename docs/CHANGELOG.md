# EnorAI Documentation Changelog

One line per documentation change: date · document · version · summary · author. Newest first. Stage transitions are recorded as `=== STAGE ... ===` markers.

---

```
=== STAGE 9 (Integration) OPENED — 2026-07-06 ===
    Connected the three product repos into one layered system: enor.dev (site)
    -> enorAi_dev_backend (public API gateway: keys/limits/usage) -> this
    middleware (core engines). Added a stateless, service-key-protected internal
    Engine API (app/public_engine/): POST /engine/v1/tokenize (real Presidio +
    ZW recognizers + tokenizer, returns the token map inline) and /engine/v1/
    validate (real risk classifier + cited clinical-rules engine mapped to the
    public passed/flagged contract). Off by default (engine_api_enabled). The
    gateway calls it service-to-service and falls back to its local lean engines
    if unreachable. 6 engine-API tests. Explained in docs/SYSTEM_INTEGRATION.md.
```

| Date | Doc | Version | Change | Author |
|---|---|---|---|---|
| 2026-07-07 | (code) | — | PII coverage: keep Presidio EMAIL_ADDRESS + CREDIT_CARD recognizers (region-agnostic, Luhn-validated) — a live test found them passing through un-scrubbed. +4 tests (test_pii_coverage.py). Passport still out of scope | Claude (for team review) |
| 2026-07-07 | PROD-RUNBOOK | 1.0.0 | New: production deployment & operations runbook — live URLs, host/Traefik, TLS via acme.sh DNS-01 (tenant catch-all gotcha), Gemini LLM config, secrets, deploy, health, troubleshooting | Claude (for team review) |
| 2026-07-07 | CD-PIPELINE | 1.0.0 | New: GitHub Actions CD for all four apps (rsync + docker compose deploy over the ci_deploy_key, smoke tests, secrets, rollback, new-subdomain cert steps) | Claude (for team review) |
| 2026-07-07 | SYS-INTEGRATION | 1.2.0 | Added live URLs + pointers to PRODUCTION.md and CD_PIPELINE.md | Claude (for team review) |
| 2026-07-07 | (deploy) | — | Deployed all three apps live on HTTPS (enorai/solace/enorai-api.shopivell.com); real Gemini LLM replacing the stub; fixed dokploy-network DB name collision (enorai-postgres-1/enorai-redis-1) | Claude (for team review) |
| 2026-07-06 | (code) | — | Added POST /engine/v1/chat: therapeutic-chatbot proxy (scrub PHI in → LLM reply → validate → trust_score → detokenize). Connects the enorai-therapeutic-chatbot to the real engines. +2 tests | Claude (for team review) |
| 2026-07-06 | SYS-INTEGRATION | 1.1.0 | Added the therapeutic chatbot as a fourth consumer (/engine/v1/chat flow) | Claude (for team review) |
| 2026-07-06 | SYS-INTEGRATION | 1.0.0 | New: end-to-end explanation of how the three repos connect (layered gateway→engine architecture, request flows, networking/secrets, rationale) | Claude (for team review) |
| 2026-07-06 | ADR-015 | ACCEPTED (proposed) | Expose the real engines as an internal, service-key-protected Engine API for the public gateway | Claude (for team review) |
| 2026-07-06 | SPEC | 1.9.0 | Integration note: internal Engine API surfaces C2 (tokenize) + C5/C6 (validate) to the gateway | Claude (for team review) |

```
=== STAGE 8 (Hardening) CLOSED — 2026-07-06 ===
    Exit criterion met: fail-closed proven, latency budgeted, secrets/encryption
    verified, review loop tooled (471 tests). See phase8_report.md.
=== STAGE 8 (Hardening) OPENED — 2026-07-05 ===
    Phase 8 hardening: failure-mode inventory FIRST (two-tier fail-closed
    policy — privacy failures fail closed in BOTH modes since shadow still
    sends real prompts to the LLM). SafetyFailure + Chaos harness + GuardedProxy
    (also the runner consolidation: guards now wrap the live LLM call behind
    pipeline_enabled). 26 fail-closed tests: in ACTIVE no failure ever delivers
    unchecked content; privacy failures never call the LLM. Measured latency
    budget (~16ms p95 added at c=1; NER-bound; ~80 rps/process ceiling) +
    locust + benchmark + regression guard. Secrets audit (none hardcoded/
    logged; refuse-to-start) + vault ciphertext-at-rest raw-dump proof + purge.
    Weekly review pack (hot/dead rules, FP candidates) + append-only tuning log
    (clinical change needs Phase 5 sign-off) + Friday ritual runbook. Residual-
    risk register. 471 tests green (60+ new).
```

| Date | Doc | Version | Change | Author |
|---|---|---|---|---|
| 2026-07-05 | P8-REPORT | 1.0.0 | New: consolidated hardening report + residual-risk register | Claude (for team review) |
| 2026-07-05 | P8-FAILURE-MODES | 1.0.0 | New: failure inventory + intended safe behaviour (design before test) | Claude (for team review) |
| 2026-07-05 | P8-LATENCY | 1.0.0 | New: measured latency budget + capacity ceiling | Claude (for team review) |
| 2026-07-05 | P8-SECRETS | 1.0.0 | New: secrets + encryption-at-rest handling, rotation, key-loss | Claude (for team review) |
| 2026-07-05 | P8-REVIEW-RITUAL | 1.0.0 | New: weekly review runbook | Claude (for team review) |
| 2026-07-05 | ADR-014 | ACCEPTED (proposed) | Fail closed by default; two-tier policy; guarded pipeline is the live path (opt-in) | Claude (for team review) |
| 2026-07-05 | SPEC | 1.8.0 | Cross-cutting hardening note; C1/C4 gain fail-closed guarded path | Claude (for team review) |
| 2026-07-05 | DOC-CONTROL | 1.4.0 | Added the five P8 docs to the map | Claude (for team review) |
| 2026-07-05 | (code) | — | Runner consolidation: GuardedProxy wired into /v1/chat/completions behind pipeline_enabled; startup checks; audit persistence unchanged | Claude (for team review) |

```
=== STAGE 7 (Internal Review Dashboard) CLOSED — 2026-07-05 ===
    Exit criterion met: read-only dashboard built & verified (no-content-exposure
    proven, three surfaces, deployed). All nine MVP components now built.
=== STAGE 7 (Internal Review Dashboard) OPENED — 2026-07-05 ===
    Phase 7 read-only dashboard: audit-schema inspection first (fields-used doc
    + fixed the lossy stage-event persistence mapping via a content-free
    allow-list). Three GET endpoints (requests list, stage-journey detail,
    overview w/ p50/p95/p99), placeholder key auth (fail-closed), zero write
    methods, cursor pagination (cap 200). React/TS/Vite/Tailwind SPA (no
    emojis/icons; status = label+shape+colour) served by FastAPI, mounted into
    the gateway at /dashboard/ui. no-content-exposure proven (canary +
    import-scan + allow-list). 427 tests green (24 new). Read-only window, not
    an app — no rule/mode editing.
```

| Date | Doc | Version | Change | Author |
|---|---|---|---|---|
| 2026-07-05 | P7-REPORT | 1.0.0 | New: three surfaces, no-content guarantee, percentiles, placeholder-auth note, limitations | Claude (for team review) |
| 2026-07-05 | P7-AUDIT-FIELDS | 1.0.0 | New: audit fields consumed; lossy-persistence gap found & resolved (content-free allow-list) | Claude (for team review) |
| 2026-07-05 | ADR-013 | ACCEPTED (proposed) | Dashboard is a read-only window over the audit store; no vault/detokenizer; p95 primacy | Claude (for team review) |
| 2026-07-05 | SPEC | 1.7.0 | C9 status → BUILT & VERIFIED | Claude (for team review) |
| 2026-07-05 | DOC-CONTROL | 1.3.0 | Added P7-REPORT + P7-AUDIT-FIELDS to the doc map | Claude (for team review) |
| 2026-07-05 | (code) | — | Fixed `stage_event_row_from_payload` lossy mapping (content-free allow-list; honours would_have_blocked); dashboard mounted into gateway | Claude (for team review) |

```
=== STAGE 6 (Mode Switch + Parity Proof) CLOSED — 2026-07-05 ===
    Exit criterion met: mode switch + parity proof (0 disallowed divergences,
    single enforcement point proven, default SHADOW). Live-proxy wiring deferred
    to the runner consolidation.
=== STAGE 6 (Mode Switch + Parity Proof) OPENED — 2026-07-05 ===
    Phase 6 mode switch: leakage audit FIRST (zero leaks — architecture already
    parity-clean), per-tenant mode config (tenant_config + mode_change_events,
    default SHADOW, audited+acknowledged ACTIVE flip), single enforcement point
    extended (would_have_softened/applied), decision Pipeline + ParityRecord,
    golden parity test (byte-identical decisions across modes) + divergence hunt
    (250 randomized pairs, 0 disallowed divergences), machine-checked single-
    point test, shadow report generator. 403 tests green (67 new). Parity is the
    product guarantee, proven not asserted (honest: evidence not formal proof).
```

| Date | Doc | Version | Change | Author |
|---|---|---|---|---|
| 2026-07-05 | P6-REPORT | 1.0.0 | New: parity invariant, golden + divergence-hunt results, per-tenant mode, sample shadow report, honest limitations | Claude (for team review) |
| 2026-07-05 | P6-LEAKAGE-AUDIT | 1.0.0 | New: mode-leakage audit (zero leaks; sanctioned exceptions documented) | Claude (for team review) |
| 2026-07-05 | ADR-012 | ACCEPTED (proposed) | Per-tenant mode; parity is the tested product guarantee; single enforcement point | Claude (for team review) |
| 2026-07-05 | SPEC | 1.6.0 | C8 status → BUILT & MEASURED (parity proven) | Claude (for team review) |
| 2026-07-05 | DOC-CONTROL | 1.2.0 | Added P6-REPORT + P6-LEAKAGE-AUDIT to the doc map | Claude (for team review) |

```
=== STAGE 5 (Outbound Safety — Clinical Rules) CLOSED — 2026-07-05 ===
    Exit criterion met: clinical rules engine built & measured (0 dangerous
    misses, block precision 1.000, shadow/active parity). Live-proxy wiring
    deferred to the runner consolidation.
=== STAGE 5 (Outbound Safety — Clinical Rules) OPENED — 2026-07-05 ===
    Phase 5 deterministic clinical rules engine + fallback injection: Pydantic
    rulebook schema (ACTIVE requires cited source + non-null value), cited YAML
    rulebook (12 ACTIVE / 9 NEEDS_CLINICAL_SOURCE — no fabricated values),
    deterministic regex extractor (reuses Phase 4 lexicon) with daily-dose math
    + uncertainty escalation, engine with zero hard-coded clinical numbers,
    source-citing fallback injector, mode-aware enforcement (shadow/active
    parity). Gates: 0 dangerous misses, block precision 1.000; 12/12 ACTIVE
    rules paired block+pass. p50 0.06ms. 336 tests green (91 new). No LLM/ML.
```

| Date | Doc | Version | Change | Author |
|---|---|---|---|---|
| 2026-07-05 | P5-REPORT | 1.0.0 | New document: Phase 5 results, cited rulebook table (ACTIVE vs NEEDS_CLINICAL_SOURCE), fail-safe/uncertainty, shadow/active parity, honest scope/limitations | Claude (for team review) |
| 2026-07-05 | CLINICAL-REVIEW | 1.0.0 | New document: rulebook sign-off register + governance posture (who reviews rules) | Claude (for team review) |
| 2026-07-05 | ADR-011 | ACCEPTED (proposed) | Clinical rules engine deterministic; rulebook is cited data; no fabricated values; fail-safe; shadow/active parity | Claude (for team review) |
| 2026-07-05 | SPEC | 1.5.0 | C6 status → BUILT & MEASURED with eval numbers | Claude (for team review) |
| 2026-07-05 | DOC-CONTROL | 1.1.0 | Added P5-REPORT + CLINICAL-REVIEW to the doc map | Claude (for team review) |

```
=== STAGE 4 (Outbound Safety) CLOSED — 2026-07-05 ===
    Exit criterion met: outbound risk classifier built & measured (HIGH recall
    1.000, 0 dangerous misses). Wiring into the live proxy path deferred to the
    runner consolidation.
=== STAGE 4 (Outbound Safety) OPENED — 2026-07-04 ===
    Phase 4 outbound risk classifier (triage): EDLIZ drug lexicon (204 entries),
    eval-first (120 responses 40/45/35, 27 traps), deterministic signal
    detectors with non-clinical-number context guard, upward-biased tiering,
    triage-only async stage (always PASS, never edits) with hashed-snippet audit
    events. Gates: HIGH recall 1.000, dangerous-miss 0, agreement 1.000, traps
    27/27. p50 0.20ms. 245 tests green (63 new). No ML.
```

| Date | Doc | Version | Change | Author |
|---|---|---|---|---|
| 2026-07-04 | P4-REPORT | 1.0.0 | New document: Phase 4 confusion matrix, HIGH-recall, dangerous-miss=0, tuning history (agreement 0.942→1.000 via 2 precision fixes + 5 taxonomy label alignments), context-guard account, EDLIZ provenance, limitations | Claude (for team review) |
| 2026-07-04 | ADR-010 | ACCEPTED (proposed) | RiskTier added to v2 contract (additive/MINOR); outbound triage is tier-only, upward-biased, no ML | Claude (for team review) |
| 2026-07-04 | CONTRACT | 2.1.0 | Added RiskTier + optional risk_tier fields (PipelineContext, StageResult) per ADR-010 | Claude (for team review) |
| 2026-07-04 | SPEC | 1.4.0 | C5 status → BUILT & MEASURED with eval numbers | Claude (for team review) |

```
=== STAGE 3 (Inbound Security) CLOSED — 2026-07-04 ===
    Exit criterion met: jailbreak detection built & measured (detection 1.000,
    FP 0.000). Wiring into the live proxy path deferred to runner consolidation.
=== STAGE 3 (Inbound Security) OPENED — 2026-07-04 ===
    Phase 3 jailbreak & adversarial-prompt detection: eval-first (60 attacks /
    6 categories, 145 benign incl. 43 traps, 20 borderline), YAML pattern layer
    with conservative obfuscation normalization, deterministic category-capped
    scorer, async detection-only stage with payload-free audit events.
    Gates: detection 1.000, FP-rate 0.000, hard-block-FP 0.000 (FP gates
    stricter than detection, ADR-009). p50 0.29ms. 182 tests green (93 new).
```

| Date | Doc | Version | Change | Author |
|---|---|---|---|---|
| 2026-07-04 | P3-REPORT | 1.0.0 | New document: Phase 3 results, tuning history (detection 0.833→1.000 via FP-safe rule broadenings), borderline analysis, latency, limitations | Claude (for team review) |
| 2026-07-04 | ADR-009 | ACCEPTED (proposed) | Jailbreak posture: optimize FP-rate first, FLAG-by-default, BLOCK only for unambiguous override/extraction; no LLM-judge inbound | Claude (for team review) |
| 2026-07-04 | SPEC | 1.3.0 | C3 status → BUILT & MEASURED with eval numbers | Claude (for team review) |

```
=== STAGE 2 (Privacy Layer) CLOSED — 2026-07-04 ===
    Exit criterion met: Presidio + tokenization round-trip verified (recall
    1.000, encrypted Postgres vault, 89 tests). Note: vault is Postgres+Fernet
    per ADR-006/DATA §2a, not Redis.
=== STAGE 2 (Privacy Layer) OPENED — 2026-07-04 ===
    Phase 2 privacy engine: eval-first build (150-note ZW clinical dataset),
    custom Presidio recognizers, deterministic reversible tokenizer, encrypted
    Postgres token vault (Fernet + 24h TTL), lenient detokenizer, async privacy
    stages + per-stage audit events. Gates: recall 1.000 overall (394/394),
    all types >=0.90, 0 zero-PII FPs, p50 20.4ms. 89 tests green.
```

| Date | Doc | Version | Change | Author |
|---|---|---|---|---|
| 2026-07-04 | P2-REPORT | 1.0.0 | New document: Phase 2 eval results, iteration history (DOB 0.729→1.000 lemma fix), latency, limitations, reproduce commands | Claude (for team review) |
| 2026-07-04 | ADR-008 | ACCEPTED (proposed) | Pipeline contract v2 (async stages, tenant-aware context) supersedes ADR-005 shapes; principles unchanged | Claude (for team review) |
| 2026-07-04 | CONTRACT | 2.0.0 | **MAJOR:** guard-stage contract is now `app/pipeline/contracts.py` (async, v2); v1 remains for runner/audit mapping until Phase 3 consolidation | Claude (for team review) |
| 2026-07-04 | DATA | 1.3.0 | §2a token vault: Postgres + Fernet encryption-at-rest + Alembic supersedes the Redis token store for the privacy engine | Claude (for team review) |
| 2026-07-04 | SPEC | 1.2.0 | C2 status → BUILT & MEASURED with eval numbers and vault amendment | Claude (for team review) |

```
=== STAGE 1 (Skeleton) CLOSED — 2026-07-04 ===
    Exit criteria met: gateway runs (live on VPS), schemas defined (API 2.0.0),
    one LLM provider connected (openai_compatible adapter, retry-tested).
=== STAGE 1 (Skeleton) OPENED — 2026-07-04 ===
    Phase 0 "contracts before code": stage contract + audit event schema locked,
    FastAPI/Redis/Postgres compose skeleton up, CI (pytest on every push) added.
    19/19 contract tests passing locally.
```

| Date | Doc | Version | Change | Author |
|---|---|---|---|---|
| 2026-07-04 | OPS | 1.3.0 | §7 Hosted deployment: live on Contabo VPS at 62.171.163.122:8000 (stub upstream, SHADOW mode); explicit compose project name + postgres healthcheck lessons recorded; redeploy + smoke procedure | Claude (for team review) |
| 2026-07-04 | API | 2.0.0 | **MAJOR (ADR-007):** proxy surface = OpenAI chat-completions format; `/v1/chat` envelope removed; error model expanded; verified end-to-end locally and on the VPS | Claude (for team review) |
| 2026-07-04 | ADR-007 | ACCEPTED (proposed) | OpenAI-compatible wire format as the public proxy surface | Claude (for team review) |
| 2026-07-04 | DATA | 1.2.0 | `error` added to action vocabulary; skeleton `audit_requests` columns live in Postgres (hashes only until C2) | Claude (for team review) |
| 2026-07-04 | ARCH | 1.2.0 | ADR-007 added to decision table | Claude (for team review) |
| 2026-07-04 | SPEC | 1.1.x | C1 walking skeleton VERIFIED end-to-end; C4 adapter+retry IN PROGRESS/tested; C7 Postgres persistence live | Claude (for team review) |
| 2026-07-04 | CONTRACT | 1.0.0 **LOCKED** | New document: pipeline stage contract (PipelineContext/StageResult/PipelineStage/runner semantics); code `app/core/contracts.py`; executable spec `tests/test_contracts.py` | Claude (for team review) |
| 2026-07-04 | ADR-006 | ACCEPTED (proposed) | PostgreSQL as audit store from day one; SQLite removed from plan | Claude (for team review) |
| 2026-07-04 | ADR-005 | ACCEPTED (proposed) | Uniform pipeline stage contract; PipelineRunner is the single enforcement point | Claude (for team review) |
| 2026-07-04 | DATA | 1.1.0 | Added §3a per-stage audit event table (`audit_stage_events`, LOCKED); §3 recast as per-request summary; SQLite→PostgreSQL per ADR-006 | Claude (for team review) |
| 2026-07-04 | ARCH | 1.1.0 | Stack row updated to Postgres-from-day-one; ADR-005/006 added; stage-contract cross-reference in §5 | Claude (for team review) |
| 2026-07-04 | SPEC | 1.1.0 | Phase 0 note (all guards implement the contract); C1, C7, C8 statuses → IN PROGRESS with Stage 1 deliverables noted | Claude (for team review) |
| 2026-07-04 | OPS | 1.1.0 | `.env` AUDIT_DB_URL → Postgres; compose service list + venv/pytest/CI run instructions | Claude (for team review) |
| 2026-07-04 | DOC-CONTROL | 1.1.0 | CONTRACT document added to the doc map | Claude (for team review) |

```
=== STAGE 0 (Inception) CLOSED — 2026-07-04 ===
    Closed by team decision to start coding ("Phase 0"). Formal sign-off of the
    Stage 0 doc suite is folded into the ADR-001..006 review noted below.
=== STAGE 0 (Inception) OPENED — 2026-07-04 ===
```

| Date | Doc | Version | Change | Author |
|---|---|---|---|---|
| 2026-07-04 | ADR-004 | ACCEPTED (proposed) | Shadow Mode before Active Mode in every deployment | Claude (for team review) |
| 2026-07-04 | ADR-003 | ACCEPTED (proposed) | Deterministic checks over LLM judges for safety verdicts | Claude (for team review) |
| 2026-07-04 | ADR-002 | ACCEPTED (proposed) | LLM must return structured JSON; rule engine never parses prose | Claude (for team review) |
| 2026-07-04 | ADR-001 | ACCEPTED (proposed) | All project storage on drive D: (`D:\EnorAI`) | Claude (for team review) |
| 2026-07-04 | ADR-000 | ACTIVE | ADR process and template established | Claude (for team review) |
| 2026-07-04 | GLOSSARY | 1.0.0 | Initial glossary | Claude (for team review) |
| 2026-07-04 | PLAN | 1.0.0 | Ownership matrix, 7-day plan, git workflow | Claude (for team review) |
| 2026-07-04 | TEST | 1.0.0 | Test pyramid, acceptance suite, adversarial corpus, graduation metrics | Claude (for team review) |
| 2026-07-04 | OPS | 1.0.0 | Config, local run, Shadow→Active graduation procedure, monitoring | Claude (for team review) |
| 2026-07-04 | THREAT | 1.0.0 | Assets, trust boundaries, threat catalogue TH-01…TH-24, accepted-risk register | Claude (for team review) |
| 2026-07-04 | DATA | 1.0.0 | Redis token store, audit/event schemas, rule registry, never-store list | Claude (for team review) |
| 2026-07-04 | API | 1.0.0 | /v1/chat contract, error model, structured LLM output envelope | Claude (for team review) |
| 2026-07-04 | SPEC | 1.0.0 | Full specifications for Components 1–9 | Claude (for team review) |
| 2026-07-04 | ARCH | 1.0.0 | Pipeline, ordering rationale, stack, trust model, failure posture | Claude (for team review) |
| 2026-07-04 | CHARTER | 1.0.0 | Problem, scope, non-goals, DoD, risks | Claude (for team review) |
| 2026-07-04 | DOC-CONTROL | 1.0.0 | Documentation governance established | Claude (for team review) |

**Stage 0 exit criterion:** documentation suite v1 reviewed and approved by Tinavo, Tanatswa, and Winston. On approval, change ADR statuses from "(proposed)" to team-ACCEPTED and open Stage 1 here.
