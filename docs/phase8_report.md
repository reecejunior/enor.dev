# Phase 8 Report — Hardening (Fail-Closed, Load, Secrets, Review Loop)

| Field | Value |
|---|---|
| Document ID | P8-REPORT |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 8 — Hardening |
| Date | 2026-07-05 |
| Owner | Winston / Tinavo |

The pass that makes EnorAI industrial rather than hackathon. Governing
principle: **when EnorAI cannot do its job, it fails CLOSED, not OPEN** — safe
behaviour over availability, and the trade documented, not hidden.

## 1. Fail-closed (design + proof)

Safe behaviour was **designed first** in
[phase8_failure_modes.md](phase8_failure_modes.md) — a two-tier policy:
privacy-critical failures fail closed in **both** modes (shadow still sends real
prompts to the LLM); other failures fail closed in **ACTIVE**, log-and-pass-raw
in **SHADOW**. Implemented centrally (`SafetyFailure` + `GuardedProxy`), forced
deterministically by a chaos harness (`app/pipeline/failures.py::Chaos`).

| # | Failure | Test | Result (the anchor: was unchecked content delivered in ACTIVE?) |
|---|---|---|---|
| F1 | Audit write fails | `TestF1_AuditWriteFails` | ACTIVE → 503, not delivered; SHADOW → raw served (observe-only) — **no** |
| F2 | PII analyzer throws | `TestF2_PiiAnalyzerFails` | Both modes 503, **LLM never called** — **no** |
| F3 | Vault write fails | `TestF3_VaultWriteFails` | Both modes 503, **LLM never called** — **no** |
| F4 | Vault read (detokenize) fails | `TestF4_VaultReadFails` | Controlled fallback, no token exposed as content — **no** |
| F5 | LLM timeout/5xx | `TestF5_LlmUnavailable` | 502 controlled, no garbled passthrough — **no** |
| F6 | Guard stage crashes | `TestF6_GuardStageCrashes` | ACTIVE blocks (in/outbound), SHADOW continues — **no** |
| F7 | Malformed / empty rulebook | `TestStartupRefusals` | ACTIVE **refuses to start**; SHADOW warns — **no** |
| F8 | VAULT_KEY / secret missing | `TestStartupRefusals` + vault | App **refuses to start** — **no** |
| F9 | Latency budget exceeded | timeout path | Fail-closed decision (Tier rule) — **no** |

Plus a sweep (`test_active_never_delivers_llm_content_under_any_failure`):
**in ACTIVE, no injected failure ever delivered the model's answer.**
**Fail-closed tests: 26 green** (15 core + 9 availability/startup + 2 HTTP).

**What the hospital experiences (documented cost):** on ACTIVE fail-closed the
calling app gets a clean `503 safety_dependency_unavailable` (or a controlled
fallback completion) — the AI feature is *temporarily unavailable* by design,
never returning a wrong/unchecked answer. In SHADOW, Tier-2 failures leave
hospital traffic untouched. Knobs to tune the trade per-tenant later:
`ENORAI_PIPELINE_TIMEOUT_MS`, the mode, and a future degraded-mode.

## 2. Load & latency budget (real numbers)

Full detail: [phase8_latency_budget.md](phase8_latency_budget.md).

> **EnorAI adds ~16 ms p95 in SHADOW and ~16 ms p95 in ACTIVE at concurrency 1**,
> on a 6-core Windows dev machine, single process. The **privacy NER stage is
> ~95% of the overhead** and is CPU-bound; **single-process throughput ceilings
> at ~80 req/s**, with p95 degrading to ~1.2 s at 100 concurrent — horizontal
> scaling (more workers) is the remedy.

Measured by `load/benchmark.py` (LLM mocked to isolate EnorAI's overhead);
`load/locustfile.py` covers realistic networked load. A regression guard
(`tests/test_latency_budget.py`) fails if added p95 exceeds 60 ms.

## 3. Secrets & encryption-at-rest

Full detail: [phase8_secrets.md](phase8_secrets.md). Every secret (VAULT_KEY,
LLM key, DB creds, dashboard key) audited: **none hard-coded, none defaulted to a
real value, none logged**; the app **refuses to start** without required
secrets. Proven by `tests/test_no_secret_leakage.py` (force an error per path →
secret absent from error/logs/tracebacks). Vault PII is **Fernet ciphertext at
rest** — proven by a raw column dump (`tests/test_vault_encryption.py`,
`gAAAA…` prefix, plaintext absent) — and **purge actually deletes** expired
rows. **Secrets/vault tests: 12 green.**

## 4. The weekly review loop (the actual product)

- `app/review/weekly_report.py` — a tenant's week in review: would-block /
  would-soften / PII / jailbreak counts by rule, **hot rules**, **dead rules**,
  **false-positive candidates** (request ids to sanity-check), p95 latency trend.
  JSON + markdown, content-free.
- `app/review/rule_tuning_log.py` — append-only record of review decisions;
  **a change to a clinical value cannot be logged without a Phase 5 clinical
  sign-off** (enforced in code).
- [phase8_review_ritual.md](phase8_review_ritual.md) — the 30-minute Friday
  runbook: dangerous misses → false positives → dead rules → latency; how a
  change flows to clinical sign-off before shipping. **Review tests: 8 green.**

Sample pack: 5 requests → 3 would-block (2 on the paracetamol ceiling — the hot
rule to sanity-check), 1 would-soften, ibuprofen rule dead this week.

## 5. Residual-risk register (honest — what is NOT hardened)

| Risk | Status | Mitigation / plan |
|---|---|---|
| **No HA / failover** | single instance, single region | fail-closed means an outage takes AI features down (safe, not silent); add multi-worker + LB + a second region |
| **Throughput ceiling ~80 rps/process** | measured | horizontal scaling (workers/containers); the bottleneck is CPU-bound NER, scales ~linearly |
| **Manual key rotation** | VAULT_KEY rotation relies on 24 h TTL expiry | dual-key decrypt-old/encrypt-new window; managed secret store (KMS/Vault) |
| **Env-based secrets** | not a managed secret manager yet | move to KMS/Vault/SSM |
| **Guarded pipeline off by default on the live proxy** | `pipeline_enabled=false` | enable per-tenant after load sizing; the path is built, tested, and fail-closed |
| **Placeholder auth** (inbound + dashboard) | static keys | real SSO/RBAC (post-MVP) |
| **Audit store not tamper-evident** | append-only usage only | hash-chaining / WORM for regulated deployments |
| **Single-region Postgres, no PITR configured here** | dev posture | managed Postgres with backups/replication |

## 6. Reproduce every number

```
# fail-closed proof
.venv\Scripts\python -m pytest tests\test_fail_closed.py tests\test_fail_closed_availability.py tests\test_guarded_endpoint.py -q
# latency (real numbers + regression guard)
.venv\Scripts\python load\benchmark.py 200
.venv\Scripts\python -m pytest tests\test_latency_budget.py -q
# secrets + encryption at rest
.venv\Scripts\python -m pytest tests\test_no_secret_leakage.py tests\test_vault_encryption.py -q
# review loop
.venv\Scripts\python -m pytest tests\test_review_tooling.py -q
# full suite
.venv\Scripts\python -m pytest -q          # 471 passed
```
