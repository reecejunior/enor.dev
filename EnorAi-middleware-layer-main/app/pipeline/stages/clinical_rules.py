"""Deterministic clinical rules stage (Phase 5) — the final output gate.

Conforms to the v2 stage contract. Reads ctx.outbound_text and ctx.risk_tier,
runs the deterministic engine, applies mode-aware enforcement, and returns a
StageResult whose:
  * verdict = the engine's TRUE verdict (always, regardless of mode);
  * transformed_text = the fallback-injected text when BLOCK+ACTIVE (or caveat
    when FLAG+ACTIVE); None in SHADOW or PASS.

Audit event carries the true verdict, fired rule ids, per-rule extracted value
vs ceiling (clinical thresholds — fine to log; NOT PII), risk_tier in, and
would_have_blocked. It NEVER contains the raw response text (only a hash).
"""

from __future__ import annotations

import asyncio
import hashlib
import time
from collections.abc import Awaitable, Callable

from app.pipeline.contracts import PipelineContext, StageResult, Verdict
from app.rules.engine import ClinicalRulesEngine
from app.rules.enforcement import enforce
from app.rules.fallback import FallbackInjector

AuditEmitter = Callable[[dict], Awaitable[None]]


class ClinicalRulesStage:
    """Evaluate the response against the cited rulebook and enforce per mode."""

    stage_name = "clinical_rules"

    def __init__(self, engine: ClinicalRulesEngine | None = None,
                 audit: AuditEmitter | None = None) -> None:
        self._engine = engine or ClinicalRulesEngine()
        self._injector = FallbackInjector(self._engine.rulebook)
        self._audit = audit

    async def run(self, ctx: PipelineContext) -> StageResult:
        start = time.perf_counter()
        original_hash = hashlib.sha256(
            (ctx.outbound_text or "").encode("utf-8")).hexdigest()[:16]
        result = await asyncio.to_thread(self._engine.evaluate, ctx.outbound_text)
        outcome = enforce(result, ctx.mode, ctx.outbound_text, self._injector)
        latency_ms = round((time.perf_counter() - start) * 1000, 3)

        if outcome.transformed_text is not None:
            ctx.outbound_text = outcome.transformed_text

        stage_result = StageResult(
            stage_name=self.stage_name,
            verdict=result.verdict,                    # true verdict, always
            transformed_text=outcome.transformed_text,  # None in SHADOW / PASS
            reasons=result.reasons,
            detections=result.detections,
            latency_ms=latency_ms,
        )
        if self._audit is not None:
            await self._audit({
                "request_id": ctx.request_id,
                "tenant_id": ctx.tenant_id,
                "mode": ctx.mode.value,
                "stage_name": self.stage_name,
                "verdict": result.verdict.value,
                "would_have_blocked": outcome.would_have_blocked,
                "would_have_softened": outcome.would_have_softened,
                "applied": outcome.applied,   # True only in ACTIVE when a change was applied
                "risk_tier_in": ctx.risk_tier.value if ctx.risk_tier else None,
                "fired_rules": result.reasons,
                # clinical thresholds (value vs ceiling) are fine to log — not PII.
                "detections": [{"rule_id": d["rule_id"], "basis": d["basis"],
                                "extracted_value": d.get("extracted_value"),
                                "ceiling": d.get("ceiling"), "unit": d.get("unit"),
                                "uncertain": d.get("uncertain")} for d in result.detections],
                "response_sha256": original_hash,  # hash of original — never raw text
                "latency_ms": latency_ms,
            })
        return stage_result
