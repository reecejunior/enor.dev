"""Inbound privacy stage — detect PII/PHI, tokenize, store mapping in the vault.

Conforms to the v2 stage contract (app/pipeline/contracts.py):
``async def run(ctx: PipelineContext) -> StageResult``.

Verdict logic (per spec): PASS with transformation when detections occur;
PASS with no transformation when clean. The privacy stage never BLOCKs — it
cleans. Audit events carry entity COUNTS BY TYPE only — never values, never
offsets into stored text.
"""

from __future__ import annotations

import asyncio
import time
from collections import Counter
from collections.abc import Awaitable, Callable
from typing import Protocol

from app.pipeline.contracts import PipelineContext, StageResult, Verdict
from app.privacy.analyzer import PrivacyAnalyzer
from app.privacy.errors import redact_privacy_errors
from app.privacy.tokenizer import tokenize

AuditEmitter = Callable[[dict], Awaitable[None]]
"""Async callable receiving one audit-event dict (see _audit_event())."""


class VaultLike(Protocol):
    """Structural type for TokenVault / InMemoryVault."""

    async def store(
        self, request_id: str, tenant_id: str, token_map: dict[str, str], entity_types: dict[str, str]
    ) -> None: ...

    async def load(self, request_id: str) -> dict[str, str]: ...


def _audit_event(ctx: PipelineContext, stage: str, counts: dict[str, int],
                 verdict: Verdict, latency_ms: float, reasons: list[str]) -> dict:
    """The audit payload: request_id, stage_name, entity counts by type,
    verdict, latency — counts and types ONLY, never values or offsets."""
    return {
        "request_id": ctx.request_id,
        "tenant_id": ctx.tenant_id,
        "mode": ctx.mode.value,
        "stage_name": stage,
        "verdict": verdict.value,
        "entity_counts": counts,
        "reasons": reasons,
        "latency_ms": latency_ms,
    }


class PrivacyInboundStage:
    """Detect -> tokenize -> vault -> emit audit."""

    stage_name = "privacy_inbound"

    def __init__(self, analyzer: PrivacyAnalyzer, vault: VaultLike,
                 audit: AuditEmitter | None = None) -> None:
        self._analyzer = analyzer
        self._vault = vault
        self._audit = audit

    @redact_privacy_errors("privacy_inbound")
    async def run(self, ctx: PipelineContext) -> StageResult:
        start = time.perf_counter()
        # spaCy analysis is CPU-bound; keep it off the event loop.
        detections = await asyncio.to_thread(self._analyzer.analyze, ctx.inbound_text)
        result = tokenize(ctx.inbound_text, detections)

        if result.changed:
            entity_types = {
                token: token.strip("<>").rsplit("_", 1)[0] for token in result.token_map
            }
            await self._vault.store(ctx.request_id, ctx.tenant_id, result.token_map, entity_types)
            ctx.inbound_text = result.text

        counts = dict(Counter(d.entity_type for d in result.detections))
        latency_ms = round((time.perf_counter() - start) * 1000, 3)
        stage_result = StageResult(
            stage_name=self.stage_name,
            verdict=Verdict.PASS,  # privacy never blocks — it cleans
            transformed_text=result.text if result.changed else None,
            reasons=[f"detected:{etype}x{n}" for etype, n in sorted(counts.items())],
            detections=[
                {"entity_type": d.entity_type, "start": d.start, "end": d.end,
                 "score": round(d.score, 3)}
                for d in result.detections
            ],
            latency_ms=latency_ms,
        )
        if self._audit is not None:
            await self._audit(_audit_event(ctx, self.stage_name, counts,
                                           Verdict.PASS, latency_ms, stage_result.reasons))
        return stage_result
