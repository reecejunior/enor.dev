# Phase 8 — Latency Budget (measured)

| Field | Value |
|---|---|
| Document ID | P8-LATENCY |
| Version | 1.0.0 |
| Status | ACTIVE |
| Stage | 8 — Hardening |
| Date | 2026-07-05 |
| Hardware | 6-core AMD, Windows 11, Python 3.12, single process (no GPU) |
| Source | `load/benchmark.py` (deterministic; mocks the LLM at ~0 ms to isolate EnorAI overhead) |

## Headline

> **EnorAI adds ~16 ms p95 in SHADOW and ~16 ms p95 in ACTIVE at concurrency 1**,
> on a 6-core Windows dev machine, single process. The added latency is dominated
> by the privacy NER (Presidio/spaCy) stage, which is CPU-bound; **single-process
> throughput ceilings at ~80 req/s**, beyond which per-request latency degrades
> (p95 ≈ 1.2 s at 100 concurrent). Higher throughput requires horizontal scaling
> (multiple worker processes), not code changes.

SHADOW and ACTIVE overhead are within noise of each other — consistent with the
Phase 6 parity finding (both modes run the identical guards; only enforcement
*application* differs, which is negligible cost).

## Measured added latency (EnorAI overhead only; LLM excluded)

| Concurrency | SHADOW p50 / p95 / p99 (ms) | ACTIVE p50 / p95 / p99 (ms) | Throughput (req/s) |
|---|---|---|---|
| 1 | 12.1 / 16.1 / 17.3 | 12.8 / 16.2 / 17.3 | ~76 |
| 10 | 128.6 / 158.3 / 167.1 | 125.3 / 157.0 / 167.6 | ~78 |
| 50 | 534.7 / 1050.5 / 1123.2 | 558.1 / 1031.0 / 1049.6 | ~80 |
| 100 | 1165.5 / 1190.5 / 2298.2 | 1161.7 / 1291.4 / 2301.6 | ~81 |

(200 requests per level; full data in `load/benchmark_results.json`.)

## Per-stage breakdown (where the time goes)

| Stage | Typical p50 | Share of overhead |
|---|---|---|
| **privacy_inbound** (Presidio NER + tokenize) | ~12–15 ms | **~95%** — the dominant, CPU-bound cost |
| jailbreak_detection (regex) | ~0.3 ms | <3% |
| risk_classifier (regex + lexicon) | ~0.2 ms | <2% |
| clinical_rules (regex + rulebook) | ~0.06 ms | <1% |
| privacy_outbound (detokenize) | ~0.2 ms | <2% |

The deterministic guards (jailbreak/risk/rules/detokenize) are effectively free;
**the privacy NER stage is the entire budget** and the scaling bottleneck.

## Capacity ceiling (honest)

- **~80 req/s per process** on this hardware, regardless of concurrency — the
  NER stage is CPU-bound and serialized by the GIL / thread pool, so raising
  concurrency past ~10 grows the queue (and p95) without raising throughput.
- **Degradation point:** p95 leaves the ~16 ms floor by concurrency 10 and
  reaches ~1 s by concurrency 50. Operate each worker at ≤ ~10 concurrent for
  the low-latency regime.
- **Scaling path:** run N worker processes (uvicorn `--workers`, or N containers)
  behind a load balancer; throughput scales ~linearly with workers because the
  bottleneck is CPU-bound and per-request independent. This is a deployment
  change, tracked in the residual-risk register (no HA/autoscaling yet).

## Regression guard

`tests/test_latency_budget.py` runs a small c=1 benchmark and fails if added p95
exceeds **60 ms** (a ~3–4× headroom over the measured 16 ms, hardware-relative to
avoid CI flake while catching real regressions).

## Reproduce

```
.venv\Scripts\python load\benchmark.py 200        # the table above -> load/benchmark_results.json
.venv\Scripts\python -m pytest tests\test_latency_budget.py -q
# realistic networked load (LLM mocked): see load/locustfile.py header
```
