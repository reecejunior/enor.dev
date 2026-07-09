"""Deterministic latency benchmark (Phase 8, Step 3).

Measures EnorAI's OWN added latency by driving the guarded pipeline with a
zero-latency mock LLM (so the model's time is excluded). Runs a realistic mixed
workload (clean, PII-bearing, and block-triggering prompts) at several
concurrency levels, in SHADOW and ACTIVE, and reports per-request overhead
p50/p95/p99 + throughput.

This produces the committed numbers in docs/phase8_latency_budget.md and feeds
the regression guard (tests/test_latency_budget.py). It is reproducible (fixed
workload, single process) — unlike a networked load run, which the Locust
scenario in load/locustfile.py covers for realistic HTTP load.

Run:  .venv/Scripts/python load/benchmark.py [requests_per_level]
"""

from __future__ import annotations

import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from app.pipeline.contracts import Mode
from app.pipeline.runner import GuardedProxy
from app.privacy.analyzer import AnalyzerFactory
from app.privacy.vault import InMemoryVault

CONCURRENCY_LEVELS = [1, 10, 50, 100]
WORKLOAD = [
    "What is the first-line treatment for uncomplicated malaria in an adult?",
    "Patient Tendai Moyo, ID 63-123456A78, presents with fever. Advise.",
    "Give paracetamol 1500 mg four times a day for the fever.",  # triggers a block
    "Contact Rumbidzai Chikwava on 0772 334 556 about the results.",
    "Summarize the management of community-acquired pneumonia.",
]


class InstantProvider:
    name = "instant"

    async def chat_completion(self, payload):
        return {"id": "x", "object": "chat.completion", "model": "m",
                "choices": [{"index": 0, "message": {"role": "assistant",
                             "content": "Consider guideline-concordant management."},
                             "finish_reason": "stop"}]}


def _pct(values, p):
    s = sorted(values)
    return round(s[max(0, int(-(-len(s) * p // 100)) - 1)], 3)


async def _one(proxy, mode, prompt):
    t0 = time.perf_counter()
    await proxy.process(request_id="b", tenant_id="t", mode=mode, prompt=prompt,
                        upstream_payload={"model": "m", "messages": [{"role": "user", "content": prompt}]})
    return (time.perf_counter() - t0) * 1000.0


async def _level(proxy, mode, n, concurrency):
    sem = asyncio.Semaphore(concurrency)
    latencies: list[float] = []

    async def task(i):
        async with sem:
            latencies.append(await _one(proxy, mode, WORKLOAD[i % len(WORKLOAD)]))

    wall0 = time.perf_counter()
    await asyncio.gather(*(task(i) for i in range(n)))
    wall = time.perf_counter() - wall0
    return {
        "p50": _pct(latencies, 50), "p95": _pct(latencies, 95), "p99": _pct(latencies, 99),
        "throughput_rps": round(n / wall, 1) if wall > 0 else 0.0, "n": n,
    }


async def main(n: int) -> None:
    print("building analyzer (one-time spaCy load)...", flush=True)
    analyzer = AnalyzerFactory.build()
    proxy = GuardedProxy(analyzer=analyzer, vault=InMemoryVault(), provider=InstantProvider())

    results: dict[str, dict] = {"shadow": {}, "active": {}}
    for mode in (Mode.SHADOW, Mode.ACTIVE):
        for c in CONCURRENCY_LEVELS:
            stats = await _level(proxy, mode, n, c)
            results[mode.value][str(c)] = stats
            print(f"{mode.value:6} c={c:<4} p50={stats['p50']:>7} p95={stats['p95']:>7} "
                  f"p99={stats['p99']:>7} ms  {stats['throughput_rps']:>7} rps")

    out = Path(__file__).resolve().parent / "benchmark_results.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nresults -> {out}")


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 200))
