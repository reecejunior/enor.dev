"""Typed response models for the read-only dashboard API (Phase 7).

Every field is content-free: ids, enums, counts, tiers, booleans, latencies,
hashes, timestamps. There is deliberately no field that could carry prompt or
response text, PII values, or detokenized names.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class RequestListRow(BaseModel):
    request_id: str
    timestamp: datetime | None
    tenant_id: str
    mode: str                       # shadow | active
    verdict: str                    # pass | flag | block
    risk_tier: str | None = None    # low | medium | high
    pii_count: int
    jailbreak_flagged: bool
    would_have_blocked: bool
    total_latency_ms: float


class RequestListResponse(BaseModel):
    rows: list[RequestListRow]
    next_cursor: str | None = None
    limit: int


class StageView(BaseModel):
    stage: str
    verdict: str
    reasons: list[str] = Field(default_factory=list)   # rule ids / category names
    detail_counts: dict = Field(default_factory=dict)  # counts / tiers / bools only
    latency_ms: float


class RequestDetail(BaseModel):
    request_id: str
    timestamp: datetime | None
    tenant_id: str
    mode: str
    verdict: str
    would_have_blocked: bool
    applied: bool
    total_latency_ms: float
    stages: list[StageView]


class LatencyPercentiles(BaseModel):
    p50: float
    p95: float
    p99: float


class OverviewBucket(BaseModel):
    bucket: str        # ISO date/hour label
    count: int


class OverviewResponse(BaseModel):
    period_from: datetime | None
    period_to: datetime | None
    tenant_id: str | None
    requests: int
    blocks: int
    would_have_blocks: int
    pii_detections: int
    jailbreak_flags: int
    latency_ms: LatencyPercentiles
    series: list[OverviewBucket] = Field(default_factory=list)
