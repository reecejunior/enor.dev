"""Outbound privacy stage — restore vault values into the LLM response.

Conforms to the v2 stage contract. Verdicts:
  PASS — every token in the response mapped (or there were none).
  FLAG — response contained bracketed tokens with no vault entry (the LLM
         invented one, e.g. <PERSON_9>): left as-is, reason
         ``unmapped_token:<PERSON_9>`` per token. Never crashes.

Audit events carry token counts and unmapped reasons only — never values.
"""

from __future__ import annotations

import time

from app.pipeline.contracts import PipelineContext, StageResult, Verdict
from app.pipeline.stages.privacy_inbound import AuditEmitter, VaultLike, _audit_event
from app.privacy.detokenizer import detokenize
from app.privacy.errors import PrivacyEngineError, redact_privacy_errors


class PrivacyOutboundStage:
    """Load mapping -> detokenize -> emit audit."""

    stage_name = "privacy_outbound"

    def __init__(self, vault: VaultLike, audit: AuditEmitter | None = None) -> None:
        self._vault = vault
        self._audit = audit

    @redact_privacy_errors("privacy_outbound")
    async def run(self, ctx: PipelineContext) -> StageResult:
        start = time.perf_counter()
        if ctx.outbound_text is None:
            raise PrivacyEngineError(self.stage_name, ValueError())  # message-free by design

        token_map = await self._vault.load(ctx.request_id)
        result = detokenize(ctx.outbound_text, token_map)

        changed = result.text != ctx.outbound_text
        if changed:
            ctx.outbound_text = result.text

        verdict = Verdict.PASS if result.clean else Verdict.FLAG
        reasons = [f"unmapped_token:{tok}" for tok in result.unmapped_tokens]
        latency_ms = round((time.perf_counter() - start) * 1000, 3)
        stage_result = StageResult(
            stage_name=self.stage_name,
            verdict=verdict,
            transformed_text=result.text if changed else None,
            reasons=reasons,
            detections=[],
            latency_ms=latency_ms,
        )
        if self._audit is not None:
            await self._audit(_audit_event(
                ctx, self.stage_name, {"restored_tokens": len(token_map)},
                verdict, latency_ms, reasons))
        return stage_result
