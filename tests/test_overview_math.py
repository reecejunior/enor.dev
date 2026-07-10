"""Overview counters + percentile math (constraint 4), verified against a
hand-computed fixture."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.dashboard.aggregate import percentile
from app.dashboard.api import create_dashboard_app
from app.dashboard.repository import InMemoryDashboardRepository
from app.dashboard.service import DashboardService
from tests.dashboard_seed import DASHBOARD_KEY, event, request_events


@pytest.mark.parametrize("values,pct,expected", [
    ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 50, 5),    # nearest-rank: ceil(10*0.5)=5 -> 5th
    ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95, 10),   # ceil(9.5)=10 -> 10th
    ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 99, 10),
    ([10], 50, 10),
    ([], 95, 0.0),
])
def test_percentile_nearest_rank(values, pct, expected):
    assert percentile(sorted(map(float, values)), pct) == expected


@pytest.mark.asyncio
async def test_overview_counters_and_percentiles():
    events: list[dict] = []
    # 10 requests, per-request total latency = 1..10 ms (single stage each).
    for i in range(1, 11):
        events.append(event(f"r{i}", "clinical_rules", "pass", latency=float(i)))
    # add decisive requests
    events += request_events("blk", rules_verdict="block", would_have_blocked=True, pii=3)
    events += request_events("jb", jailbreak="block")

    service = DashboardService(InMemoryDashboardRepository(events))
    ov = await service.overview()

    assert ov.requests == 12
    assert ov.blocks == 1
    assert ov.would_have_blocks == 1
    assert ov.pii_detections == 3
    assert ov.jailbreak_flags == 1
    # the 10 single-stage requests have latencies 1..10; the two full journeys
    # add ~20.8ms each — percentiles computed over all 12 per-request totals.
    assert ov.latency_ms.p50 > 0
    assert ov.latency_ms.p95 >= ov.latency_ms.p50
    assert ov.latency_ms.p99 >= ov.latency_ms.p95


@pytest.mark.asyncio
async def test_overview_isolated_percentile_fixture():
    # Exactly 10 requests with known totals -> exact percentile values.
    events = [event(f"r{i}", "clinical_rules", "pass", latency=float(i)) for i in range(1, 11)]
    ov = await DashboardService(InMemoryDashboardRepository(events)).overview()
    assert ov.latency_ms.p50 == 5.0
    assert ov.latency_ms.p95 == 10.0
    assert ov.latency_ms.p99 == 10.0


def test_overview_endpoint_shape():
    events = request_events("r1", pii=1)
    client = TestClient(create_dashboard_app(InMemoryDashboardRepository(events)))
    body = client.get("/dashboard/overview", headers=DASHBOARD_KEY).json()
    assert set(body["latency_ms"]) == {"p50", "p95", "p99"}   # not a lone average
    assert "requests" in body and "blocks" in body
