"""Outbound response risk-classification stage (Phase 4).

Conforms to the v2 stage contract (app/pipeline/contracts.py):
``async def run(ctx: PipelineContext) -> StageResult``.

TRIAGE ONLY. This stage:
  * reads ctx.outbound_text (the LLM response);
  * assigns a RiskTier (LOW/MEDIUM/HIGH) telling Phase 5 how hard to work;
  * sets risk_tier on both the StageResult and (the caller copies it to) the
    context;
  * ALWAYS returns Verdict.PASS — it never blocks, never edits, never judges
    clinical correctness (that is Phase 5);
  * never sets transformed_text.

If outbound_text is None it returns PASS with tier LOW and reason
"no_outbound_text".

Audit event carries the assigned tier, fired signal categories with counts, and
latency — NO raw response text and NO raw matched snippets (constraint 6):
detections keep offsets + a snippet hash only.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

from app.pipeline.contracts import PipelineContext, RiskTier, StageResult, Verdict
from app.risk.classifier import RiskClassifier

AuditEmitter = Callable[[dict], Awaitable[None]]


class RiskClassifierStage:
    """Assigns an outbound risk tier for downstream scrutiny routing."""

    stage_name = "risk_classifier"

    def __init__(self, classifier: RiskClassifier | None = None,
                 audit: AuditEmitter | None = None) -> None:
        self._classifier = classifier or RiskClassifier()
        self._audit = audit

    async def run(self, ctx: PipelineContext) -> StageResult:
        start = time.perf_counter()
        result = await asyncio.to_thread(self._classifier.classify, ctx.outbound_text)
        latency_ms = round((time.perf_counter() - start) * 1000, 3)

        ctx.risk_tier = result.tier  # publish the tier for the next stage

        stage_result = StageResult(
            stage_name=self.stage_name,
            verdict=Verdict.PASS,          # triage only — always PASS
            transformed_text=None,         # never edits
            risk_tier=result.tier,
            reasons=result.reasons,        # category names that drove the tier
            detections=result.detections,  # offsets + snippet HASH, no raw text
            latency_ms=latency_ms,
        )
        if self._audit is not None:
            await self._audit({
                "request_id": ctx.request_id,
                "tenant_id": ctx.tenant_id,
                "mode": ctx.mode.value,
                "stage_name": self.stage_name,
                "verdict": Verdict.PASS.value,
                "risk_tier": result.tier.value,
                "category_counts": result.category_counts,
                "latency_ms": latency_ms,
            })
        return stage_result
