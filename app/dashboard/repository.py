"""Storage access for the dashboard (Phase 7) — READ-ONLY over the audit store.

Two implementations behind one interface:
  * `PostgresDashboardRepository` — async reads of `audit_stage_events`.
  * `InMemoryDashboardRepository` — a list of stage-event dicts, for tests.

CRITICAL: this layer reads `audit_stage_events` ONLY. It does not import, query,
or reference the token vault or the detokenizer, and it has no write path. There
is no method that mutates anything.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.audit.models import AuditStageEventRow


class DashboardRepository(ABC):
    """Read-only access to stage-event rows. No write methods exist by design."""

    @abstractmethod
    async def recent_request_ids(
        self, *, tenant_id: Optional[str], mode: Optional[str],
        date_from: Optional[datetime], date_to: Optional[datetime],
        cursor_ts: Optional[datetime], scan_limit: int,
    ) -> list[tuple[str, datetime]]:
        """Distinct request_ids (with representative timestamp) newest-first."""

    @abstractmethod
    async def events_for_requests(self, request_ids: list[str]) -> list[dict]:
        """All stage events for the given request_ids."""

    @abstractmethod
    async def events_in_range(
        self, *, tenant_id: Optional[str],
        date_from: Optional[datetime], date_to: Optional[datetime],
    ) -> list[dict]:
        """All stage events in a range (for the overview counters)."""

    @abstractmethod
    async def events_for_request(self, request_id: str) -> list[dict]:
        """All stage events for one request (for the detail view)."""


def _row_to_dict(row: AuditStageEventRow) -> dict[str, Any]:
    return {
        "request_id": row.request_id, "client_id": row.client_id, "mode": row.mode,
        "stage": row.stage, "direction": row.direction, "verdict": row.verdict,
        "would_have_blocked": row.would_have_blocked, "reasons": row.reasons or [],
        "details": row.details or {}, "latency_ms": row.latency_ms,
        "timestamp": row.timestamp,
    }


class PostgresDashboardRepository(DashboardRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)

    def _filters(self, tenant_id, mode, date_from, date_to):
        conds = []
        if tenant_id:
            conds.append(AuditStageEventRow.client_id == tenant_id)
        if mode:
            conds.append(AuditStageEventRow.mode == mode.upper())
        if date_from:
            conds.append(AuditStageEventRow.timestamp >= date_from)
        if date_to:
            conds.append(AuditStageEventRow.timestamp < date_to)  # exclusive upper bound
        return conds

    async def recent_request_ids(self, *, tenant_id, mode, date_from, date_to,
                                 cursor_ts, scan_limit):
        conds = self._filters(tenant_id, mode, date_from, date_to)
        if cursor_ts:
            conds.append(AuditStageEventRow.timestamp < cursor_ts)
        async with self._sessions() as s:
            rows = (await s.execute(
                select(AuditStageEventRow.request_id, AuditStageEventRow.timestamp)
                .where(and_(*conds)) if conds else
                select(AuditStageEventRow.request_id, AuditStageEventRow.timestamp)
            )).all()
        # Reduce to one representative (max) timestamp per request, newest first.
        latest: dict[str, datetime] = {}
        for rid, ts in rows:
            if rid not in latest or ts > latest[rid]:
                latest[rid] = ts
        ordered = sorted(latest.items(), key=lambda x: x[1], reverse=True)
        return ordered[:scan_limit]

    async def events_for_requests(self, request_ids):
        if not request_ids:
            return []
        async with self._sessions() as s:
            rows = (await s.execute(
                select(AuditStageEventRow).where(
                    AuditStageEventRow.request_id.in_(request_ids))
            )).scalars().all()
        return [_row_to_dict(r) for r in rows]

    async def events_in_range(self, *, tenant_id, date_from, date_to):
        conds = self._filters(tenant_id, None, date_from, date_to)
        async with self._sessions() as s:
            stmt = select(AuditStageEventRow)
            if conds:
                stmt = stmt.where(and_(*conds))
            rows = (await s.execute(stmt)).scalars().all()
        return [_row_to_dict(r) for r in rows]

    async def events_for_request(self, request_id):
        async with self._sessions() as s:
            rows = (await s.execute(
                select(AuditStageEventRow).where(
                    AuditStageEventRow.request_id == request_id)
            )).scalars().all()
        return [_row_to_dict(r) for r in rows]


class InMemoryDashboardRepository(DashboardRepository):
    """Test double backed by a list of stage-event dicts."""

    def __init__(self, events: list[dict] | None = None) -> None:
        self.events: list[dict] = list(events or [])

    def _match(self, e, tenant_id, mode, date_from, date_to) -> bool:
        if tenant_id and e.get("client_id") != tenant_id:
            return False
        if mode and str(e.get("mode", "")).upper() != mode.upper():
            return False
        if date_from and e.get("timestamp") is not None and e["timestamp"] < date_from:
            return False
        if date_to and e.get("timestamp") is not None and e["timestamp"] >= date_to:
            return False
        return True

    async def recent_request_ids(self, *, tenant_id, mode, date_from, date_to,
                                 cursor_ts, scan_limit):
        latest: dict[str, datetime] = {}
        for e in self.events:
            if not self._match(e, tenant_id, mode, date_from, date_to):
                continue
            ts = e.get("timestamp")
            if cursor_ts and ts is not None and ts >= cursor_ts:
                continue
            rid = e["request_id"]
            if ts is not None and (rid not in latest or ts > latest[rid]):
                latest[rid] = ts
        ordered = sorted(latest.items(), key=lambda x: x[1], reverse=True)
        return ordered[:scan_limit]

    async def events_for_requests(self, request_ids):
        ids = set(request_ids)
        return [e for e in self.events if e["request_id"] in ids]

    async def events_in_range(self, *, tenant_id, date_from, date_to):
        return [e for e in self.events
                if self._match(e, tenant_id, None, date_from, date_to)]

    async def events_for_request(self, request_id):
        return [e for e in self.events if e["request_id"] == request_id]
