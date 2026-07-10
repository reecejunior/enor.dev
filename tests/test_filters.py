"""Filter behaviour for the requests list (constraint: filters narrow results;
date range inclusive-from / exclusive-to as documented)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.dashboard.repository import InMemoryDashboardRepository
from app.dashboard.service import DashboardService
from tests.dashboard_seed import request_events


def _service(events) -> DashboardService:
    return DashboardService(InMemoryDashboardRepository(events))


@pytest.mark.asyncio
async def test_tenant_filter():
    events = (request_events("a1", tenant="hosp-a")
              + request_events("b1", tenant="hosp-b"))
    rows = (await _service(events).list_requests(tenant_id="hosp-a")).rows
    assert {r.request_id for r in rows} == {"a1"}


@pytest.mark.asyncio
async def test_mode_filter():
    events = (request_events("s1", mode="SHADOW")
              + request_events("a1", mode="ACTIVE"))
    rows = (await _service(events).list_requests(mode="active")).rows
    assert {r.request_id for r in rows} == {"a1"}


@pytest.mark.asyncio
async def test_verdict_filter_post_aggregation():
    events = (request_events("pass1", rules_verdict="pass")
              + request_events("blk1", rules_verdict="block", would_have_blocked=True))
    rows = (await _service(events).list_requests(verdict="block")).rows
    assert {r.request_id for r in rows} == {"blk1"}


@pytest.mark.asyncio
async def test_risk_tier_filter():
    events = (request_events("lo", risk_tier="low")
              + request_events("hi", risk_tier="high"))
    rows = (await _service(events).list_requests(risk_tier="high")).rows
    assert {r.request_id for r in rows} == {"hi"}


@pytest.mark.asyncio
async def test_date_range_inclusive_from_exclusive_to():
    t1 = datetime(2026, 6, 10, tzinfo=timezone.utc)
    t2 = datetime(2026, 6, 20, tzinfo=timezone.utc)
    events = (request_events("early", ts=t1) + request_events("late", ts=t2))
    # from=t1 (inclusive) .. to=t2 (exclusive) -> only 'early'
    rows = (await _service(events).list_requests(date_from=t1, date_to=t2)).rows
    assert {r.request_id for r in rows} == {"early"}


@pytest.mark.asyncio
async def test_no_match_returns_empty():
    rows = (await _service(request_events("a1")).list_requests(tenant_id="nobody")).rows
    assert rows == []
