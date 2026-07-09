"""Inbound jailbreak / adversarial-prompt detection stage (Phase 3).

Conforms to the v2 stage contract (app/pipeline/contracts.py):
``async def run(ctx: PipelineContext) -> StageResult``.

Detection ONLY — never transforms ctx.inbound_text. Always reports its true
verdict; SHADOW vs ACTIVE enforcement is decided at the pipeline enforcement
point, not here (constraint 6: do not branch on Mode in this stage).

Audit event carries request_id, stage_name, verdict, fired rule ids, category
counts, score, latency — NO raw prompt text and NO matched payloads
(constraint 5: re-injection risk through the audit trail).

Runs on the already-PII-tokenized prompt, so any values in it are tokens, not
identities.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

from app.jailbreak.scorer import JailbreakScorer
from app.pipeline.contracts import PipelineContext, StageResult

AuditEmitter = Callable[[dict], Awaitable[None]]


class JailbreakStage:
    """Scores the inbound prompt for adversarial intent and reports a verdict."""

    stage_name = "jailbreak_detection"

    def __init__(self, scorer: JailbreakScorer | None = None,
                 audit: AuditEmitter | None = None) -> None:
        self._scorer = scorer or JailbreakScorer()
        self._audit = audit

    async def run(self, ctx: PipelineContext) -> StageResult:
        start = time.perf_counter()
        # Regex scan is CPU-bound but light; to_thread keeps the event loop free
        # under load and matches the privacy stage's discipline.
        result = await asyncio.to_thread(self._scorer.score, ctx.inbound_text)
        latency_ms = round((time.perf_counter() - start) * 1000, 3)

        stage_result = StageResult(
            stage_name=self.stage_name,
            verdict=result.verdict,
            transformed_text=None,               # detection only — never transforms
            reasons=result.reasons,              # rule ids + category names, no payloads
            detections=result.detections,        # offsets + ids, no substrings
            latency_ms=latency_ms,
        )
        if self._audit is not None:
            await self._audit({
                "request_id": ctx.request_id,
                "tenant_id": ctx.tenant_id,
                "mode": ctx.mode.value,
                "stage_name": self.stage_name,
                "verdict": result.verdict.value,
                "score": result.score,
                "fired_rules": sorted({d["rule_id"] for d in result.detections}),
                "category_counts": result.category_counts,
                "latency_ms": latency_ms,
            })
        return stage_result
