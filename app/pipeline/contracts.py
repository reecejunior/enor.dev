"""Pipeline v2 contract — FIXED interface for all guard stages (Phase 2+).

These shapes are contract-locked exactly as specified in the Phase 2 build
order; do not "improve" them. Supersession of the Phase 0 shapes in
app/core/contracts.py is recorded in docs/adr/ADR-008-pipeline-contract-v2.md;
the v1 module remains only for the existing audit-event mapping until
consolidation.

Every stage is an async callable: ``async def run(ctx: PipelineContext) -> StageResult``.
"""

from enum import Enum

from pydantic import BaseModel, Field


class Verdict(str, Enum):
    PASS = "pass"
    FLAG = "flag"
    BLOCK = "block"


class RiskTier(str, Enum):
    """Outbound triage tier (Phase 4). How much downstream scrutiny (Phase 5)
    the LLM response deserves — NOT a judgment of clinical correctness."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Mode(str, Enum):
    SHADOW = "shadow"
    ACTIVE = "active"


class PipelineContext(BaseModel):
    request_id: str
    tenant_id: str
    mode: Mode
    inbound_text: str                 # current (possibly transformed) prompt text
    outbound_text: str | None = None  # current (possibly transformed) response text
    risk_tier: RiskTier | None = None  # set by the Phase 4 risk classifier stage
    metadata: dict = Field(default_factory=dict)


class StageResult(BaseModel):
    stage_name: str
    verdict: Verdict
    transformed_text: str | None = None   # None means "no change"
    risk_tier: RiskTier | None = None     # set by the risk classifier; None otherwise
    reasons: list[str] = Field(default_factory=list)  # NEVER contains raw PII values
    detections: list[dict] = Field(default_factory=list)  # entity_type, start, end, score — NO raw values
    latency_ms: float
