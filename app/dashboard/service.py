"""Dashboard service (Phase 7) — turns audit-store reads into the three view
models. Read-only; aggregation is delegated to the pure helpers in
`aggregate.py`. No content is ever produced that the audit store did not hold.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from app.dashboard import aggregate as agg
from app.dashboard.repository import DashboardRepository
from app.dashboard.schemas import (
    LatencyPercentiles,
    OverviewBucket,
    OverviewResponse,
    RequestDetail,
    RequestListResponse,
    RequestListRow,
    StageView,
)


class DashboardService:
    def __init__(self, repo: DashboardRepository) -> None:
        self._repo = repo

    async def list_requests(
        self, *, tenant_id: Optional[str] = None, mode: Optional[str] = None,
        verdict: Optional[str] = None, risk_tier: Optional[str] = None,
        date_from: Optional[datetime] = None, date_to: Optional[datetime] = None,
        limit: int = 50, cursor: Optional[str] = None,
    ) -> RequestListResponse:
        """Paginated request list. tenant/mode/date drive pagination; verdict and
        risk_tier are applied post-aggregation (documented in the report)."""
        cursor_ts = _parse_cursor(cursor)
        # Scan a bounded window of recent requests, then filter/aggregate.
        scan = min(max(limit * 3, limit + 1), 600)
        recent = await self._repo.recent_request_ids(
            tenant_id=tenant_id, mode=mode, date_from=date_from, date_to=date_to,
            cursor_ts=cursor_ts, scan_limit=scan,
        )
        ids = [rid for rid, _ in recent]
        events = await self._repo.events_for_requests(ids)
        by_request: dict[str, list[dict]] = {}
        for e in events:
            by_request.setdefault(e["request_id"], []).append(e)

        rows: list[RequestListRow] = []
        last_ts: Optional[datetime] = None
        for rid, ts in recent:
            summary = agg.summarize_request(rid, by_request.get(rid, []))
            if verdict and summary["verdict"] != verdict.lower():
                continue
            if risk_tier and (summary["risk_tier"] or "") != risk_tier.lower():
                continue
            rows.append(RequestListRow(**summary))
            last_ts = ts
            if len(rows) >= limit:
                break

        next_cursor = last_ts.isoformat() if (last_ts and len(rows) >= limit) else None
        return RequestListResponse(rows=rows, next_cursor=next_cursor, limit=limit)

    async def get_request(self, request_id: str) -> RequestDetail | None:
        events = await self._repo.events_for_request(request_id)
        if not events:
            return None
        ordered = agg.order_stages(events)
        stages = [
            StageView(
                stage=e["stage"], verdict=e.get("verdict", "pass"),
                reasons=list(e.get("reasons") or []),
                detail_counts=dict(e.get("details") or {}),
                latency_ms=float(e.get("latency_ms") or 0.0),
            )
            for e in ordered
        ]
        summary = agg.summarize_request(request_id, events)
        return RequestDetail(
            request_id=request_id, timestamp=summary["timestamp"],
            tenant_id=summary["tenant_id"], mode=summary["mode"],
            verdict=summary["verdict"], would_have_blocked=summary["would_have_blocked"],
            applied=agg.applied(events), total_latency_ms=summary["total_latency_ms"],
            stages=stages,
        )

    async def overview(
        self, *, tenant_id: Optional[str] = None,
        date_from: Optional[datetime] = None, date_to: Optional[datetime] = None,
    ) -> OverviewResponse:
        events = await self._repo.events_in_range(
            tenant_id=tenant_id, date_from=date_from, date_to=date_to)
        by_request: dict[str, list[dict]] = {}
        for e in events:
            by_request.setdefault(e["request_id"], []).append(e)

        blocks = would_blocks = pii = jb = 0
        per_request_latency: list[float] = []
        buckets: dict[str, int] = {}
        for rid, ev in by_request.items():
            summary = agg.summarize_request(rid, ev)
            if summary["verdict"] == "block":
                blocks += 1
            if summary["would_have_blocked"]:
                would_blocks += 1
            pii += summary["pii_count"]
            if summary["jailbreak_flagged"]:
                jb += 1
            per_request_latency.append(summary["total_latency_ms"])
            ts = summary["timestamp"]
            if ts is not None:
                buckets[ts.date().isoformat()] = buckets.get(ts.date().isoformat(), 0) + 1

        lat = sorted(per_request_latency)
        return OverviewResponse(
            period_from=date_from, period_to=date_to, tenant_id=tenant_id,
            requests=len(by_request), blocks=blocks, would_have_blocks=would_blocks,
            pii_detections=pii, jailbreak_flags=jb,
            latency_ms=LatencyPercentiles(
                p50=agg.percentile(lat, 50), p95=agg.percentile(lat, 95),
                p99=agg.percentile(lat, 99)),
            series=[OverviewBucket(bucket=b, count=c) for b, c in sorted(buckets.items())],
        )


def _parse_cursor(cursor: Optional[str]) -> Optional[datetime]:
    if not cursor:
        return None
    try:
        return datetime.fromisoformat(cursor)
    except ValueError:
        return None
