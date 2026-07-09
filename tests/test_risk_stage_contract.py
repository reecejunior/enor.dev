"""Risk-classifier stage contract conformance: always PASS verdict, never
mutates outbound_text, sets risk_tier, populates latency, handles None."""

from __future__ import annotations

import pytest

from app.pipeline.contracts import Mode, PipelineContext, RiskTier, Verdict
from app.pipeline.stages.risk_classifier import RiskClassifierStage

HIGH = "Give paracetamol 1 g PO QDS."
LOW = "Malaria is transmitted by mosquitoes."


def ctx(outbound: str | None) -> PipelineContext:
    return PipelineContext(request_id="r", tenant_id="t", mode=Mode.SHADOW,
                           inbound_text="q", outbound_text=outbound)


@pytest.mark.asyncio
class TestRiskStageContract:
    async def test_always_pass_and_sets_tier(self):
        result = await RiskClassifierStage().run(ctx(HIGH))
        assert result.verdict is Verdict.PASS       # triage never blocks
        assert result.risk_tier is RiskTier.HIGH
        assert result.transformed_text is None      # never edits
        assert result.latency_ms >= 0

    async def test_publishes_tier_to_context(self):
        c = ctx(HIGH)
        await RiskClassifierStage().run(c)
        assert c.risk_tier is RiskTier.HIGH         # next stage reads this

    async def test_never_mutates_outbound_text(self):
        c = ctx(HIGH)
        before = c.outbound_text
        await RiskClassifierStage().run(c)
        assert c.outbound_text == before

    async def test_none_outbound_is_low_with_reason(self):
        result = await RiskClassifierStage().run(ctx(None))
        assert result.verdict is Verdict.PASS
        assert result.risk_tier is RiskTier.LOW
        assert "no_outbound_text" in result.reasons

    async def test_low_tier_for_general_info(self):
        result = await RiskClassifierStage().run(ctx(LOW))
        assert result.risk_tier is RiskTier.LOW

    async def test_detections_carry_hash_not_snippet(self):
        result = await RiskClassifierStage().run(ctx(HIGH))
        for det in result.detections:
            assert "snippet_hash" in det
            assert "snippet" not in det and "text" not in det
