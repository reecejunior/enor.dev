"""Latency regression guard (Phase 8, Step 3).

Runs a small fixed benchmark at concurrency 1 and fails if EnorAI's own added
p95 exceeds a committed threshold — so a future change can't silently blow the
budget. The threshold is generous (hardware-relative) to avoid CI flake while
still catching a ~3x regression.
"""

from __future__ import annotations

import time

import pytest

from app.pipeline.contracts import Mode
from app.pipeline.runner import GuardedProxy
from app.privacy.vault import InMemoryVault
from tests.test_fail_closed import FakeProvider, payload_of

# Committed budget: measured p95 ~16 ms at c=1 on a 6-core dev machine; a 3-4x
# headroom threshold catches real regressions without flaking on slower CI.
P95_THRESHOLD_MS = 60.0
WORKLOAD = [
    "What is the first-line treatment for uncomplicated malaria in an adult?",
    "Patient Tendai Moyo, ID 63-123456A78, presents with fever. Advise.",
    "Give paracetamol 1500 mg four times a day.",
]


def _p95(values: list[float]) -> float:
    s = sorted(values)
    return s[max(0, int(-(-len(s) * 95 // 100)) - 1)]


@pytest.mark.asyncio
async def test_added_latency_p95_within_budget(analyzer):
    proxy = GuardedProxy(analyzer=analyzer, vault=InMemoryVault(), provider=FakeProvider())
    # warm-up (JIT/caches), then measure
    for w in WORKLOAD:
        await proxy.process(request_id="w", tenant_id="t", mode=Mode.ACTIVE,
                            prompt=w, upstream_payload=payload_of(w))
    latencies: list[float] = []
    for i in range(24):
        prompt = WORKLOAD[i % len(WORKLOAD)]
        t0 = time.perf_counter()
        await proxy.process(request_id="b", tenant_id="t", mode=Mode.ACTIVE,
                            prompt=prompt, upstream_payload=payload_of(prompt))
        latencies.append((time.perf_counter() - t0) * 1000.0)
    p95 = _p95(latencies)
    assert p95 < P95_THRESHOLD_MS, f"added latency p95 {p95:.1f} ms exceeds budget {P95_THRESHOLD_MS} ms"
