"""EnorAI audit event schema — the second Phase 0 contract.

One JSON structure that every pipeline stage emits, defined once so that
Component 7 (persistence) reduces to an INSERT statement.

CONTRACT-GOVERNED: specified in docs/05-data-and-logging-schema.md §3a and
docs/10-pipeline-stage-contract.md §5. Changes require the DOC-CONTROL §4
amendment procedure and all-team review (PLAN §3 shared decision: logging schema).

Privacy invariant (DATA §1/§7): an AuditEvent must never carry raw PII/PHI.
It inherits that property from StageResult, whose `reasons`/`details` carry
rule IDs, pattern names, and entity *types* only.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.core.contracts import Direction, Mode, PipelineContext, StageResult, Verdict


class AuditEvent(BaseModel):
    """One stage decision, ready for persistence (table `audit_stage_events`)."""

    model_config = ConfigDict(frozen=True)

    event_id: str = Field(default_factory=lambda: str(uuid4()))
    request_id: str
    client_id: str
    mode: Mode                     # regime the decision was made under (ADR-004)
    stage: str                     # e.g. "pii_tokenization", "jailbreak_detection"
    direction: Direction
    verdict: Verdict
    would_have_blocked: bool       # True when verdict=BLOCK in SHADOW — the graduation metric
    reasons: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)
    latency_ms: float
    timestamp: datetime            # stage completion time, UTC (from StageResult)

    @classmethod
    def from_stage_result(cls, ctx: PipelineContext, result: StageResult) -> "AuditEvent":
        """The only sanctioned constructor in pipeline code — keeps the mapping in one place."""
        return cls(
            request_id=ctx.request_id,
            client_id=ctx.client_id,
            mode=ctx.mode,
            stage=result.stage,
            direction=result.direction,
            verdict=result.verdict,
            would_have_blocked=(
                result.verdict is Verdict.BLOCK and ctx.mode is Mode.SHADOW
            ),
            reasons=result.reasons,
            details=result.details,
            latency_ms=result.latency_ms,
            timestamp=result.timestamp,
        )

    def to_json(self) -> str:
        """Canonical wire/storage form: one JSON object, one line."""
        return self.model_dump_json()
