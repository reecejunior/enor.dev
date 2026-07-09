"""Privacy pipeline stages — contract conformance, verdict logic, audit shape."""

from __future__ import annotations

import pytest

from app.pipeline.contracts import Mode, PipelineContext, StageResult, Verdict
from app.pipeline.stages.privacy_inbound import PrivacyInboundStage
from app.pipeline.stages.privacy_outbound import PrivacyOutboundStage
from app.privacy.vault import InMemoryVault

PII_TEXT = ("Patient Tendai Moyo, ID 63-123456A78, contact 0772 334 556, "
            "presents with fever. Started on artemether-lumefantrine.")
CLEAN_TEXT = "Ward round summary: all patients stable, oxygen points serviced."


def make_ctx(text: str) -> PipelineContext:
    return PipelineContext(request_id="req-1", tenant_id="hospital-a",
                           mode=Mode.SHADOW, inbound_text=text)


class AuditCapture:
    def __init__(self) -> None:
        self.events: list[dict] = []

    async def __call__(self, event: dict) -> None:
        self.events.append(event)


@pytest.mark.asyncio
class TestInboundStage:
    async def test_pass_with_transformation_when_pii_found(self, analyzer):
        vault, audit = InMemoryVault(), AuditCapture()
        ctx = make_ctx(PII_TEXT)
        result = await PrivacyInboundStage(analyzer, vault, audit).run(ctx)

        assert isinstance(result, StageResult)
        assert result.verdict is Verdict.PASS          # privacy never blocks
        assert result.transformed_text is not None
        assert "Tendai" not in ctx.inbound_text        # ctx text was scrubbed
        assert "<PERSON_1>" in ctx.inbound_text
        assert result.latency_ms > 0
        assert vault.data["req-1"]                     # mapping stored

    async def test_pass_without_transformation_when_clean(self, analyzer):
        ctx = make_ctx(CLEAN_TEXT)
        result = await PrivacyInboundStage(analyzer, InMemoryVault()).run(ctx)
        assert result.verdict is Verdict.PASS
        assert result.transformed_text is None         # None means "no change"
        assert ctx.inbound_text == CLEAN_TEXT

    async def test_audit_event_carries_counts_only(self, analyzer):
        audit = AuditCapture()
        await PrivacyInboundStage(analyzer, InMemoryVault(), audit).run(make_ctx(PII_TEXT))
        (event,) = audit.events
        assert event["stage_name"] == "privacy_inbound"
        assert event["entity_counts"].get("PERSON", 0) >= 1
        assert all(isinstance(v, int) for v in event["entity_counts"].values())
        flat = str(event)
        assert "Tendai" not in flat and "63-123456A78" not in flat  # counts only, never values

    async def test_detections_expose_no_values(self, analyzer):
        result = await PrivacyInboundStage(analyzer, InMemoryVault()).run(make_ctx(PII_TEXT))
        for det in result.detections:
            assert set(det) == {"entity_type", "start", "end", "score"}


@pytest.mark.asyncio
class TestOutboundStage:
    async def test_restores_values(self, analyzer):
        vault = InMemoryVault()
        ctx = make_ctx(PII_TEXT)
        await PrivacyInboundStage(analyzer, vault).run(ctx)

        ctx.outbound_text = f"Advice for {'<PERSON_1>'}: continue treatment."
        result = await PrivacyOutboundStage(vault).run(ctx)
        assert result.verdict is Verdict.PASS
        assert ctx.outbound_text == "Advice for Tendai Moyo: continue treatment."

    async def test_invented_token_flags_not_crashes(self, analyzer):
        vault = InMemoryVault()
        ctx = make_ctx(PII_TEXT)
        await PrivacyInboundStage(analyzer, vault).run(ctx)

        ctx.outbound_text = "Refer <PERSON_9> for review."
        result = await PrivacyOutboundStage(vault).run(ctx)
        assert result.verdict is Verdict.FLAG
        assert "unmapped_token:<PERSON_9>" in result.reasons
        assert "<PERSON_9>" in ctx.outbound_text       # left as-is
