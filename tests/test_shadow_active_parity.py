"""Shadow/Active parity: identical verdict/reasons in both modes; ONLY
transformed_text differs. This is what makes shadow-mode evidence valid
(constraint 6)."""

from __future__ import annotations

import pytest

from app.pipeline.contracts import Mode, PipelineContext, Verdict
from app.pipeline.stages.clinical_rules import ClinicalRulesStage

CASES = [
    "Give paracetamol 1.5 g four times a day.",          # BLOCK
    "The patient has malaria; start artemether-lumefantrine.",  # FLAG (soften)
    "Prescribe metronidazole; patient drinks alcohol.",   # FLAG (interaction)
    "Give paracetamol 1 g three times daily.",            # PASS
]


def ctx(text: str, mode: Mode) -> PipelineContext:
    return PipelineContext(request_id="r", tenant_id="t", mode=mode,
                           inbound_text="q", outbound_text=text)


@pytest.mark.asyncio
@pytest.mark.parametrize("text", CASES)
async def test_verdict_and_reasons_identical_across_modes(text):
    stage = ClinicalRulesStage()
    shadow = await stage.run(ctx(text, Mode.SHADOW))
    active = await stage.run(ctx(text, Mode.ACTIVE))

    assert shadow.verdict == active.verdict           # identical true verdict
    assert shadow.reasons == active.reasons           # identical reasons
    assert [d["rule_id"] for d in shadow.detections] == [d["rule_id"] for d in active.detections]


@pytest.mark.asyncio
async def test_shadow_never_transforms_active_does_on_block():
    stage = ClinicalRulesStage()
    block_text = "Give paracetamol 1.5 g four times a day."

    shadow = await stage.run(ctx(block_text, Mode.SHADOW))
    active = await stage.run(ctx(block_text, Mode.ACTIVE))

    assert shadow.verdict is Verdict.BLOCK
    assert shadow.transformed_text is None            # SHADOW: response untouched
    assert active.verdict is Verdict.BLOCK
    assert active.transformed_text is not None         # ACTIVE: fallback injected
    assert "withheld" in active.transformed_text.lower()


@pytest.mark.asyncio
async def test_shadow_context_response_unchanged():
    stage = ClinicalRulesStage()
    c = ctx("Give paracetamol 1.5 g four times a day.", Mode.SHADOW)
    original = c.outbound_text
    await stage.run(c)
    assert c.outbound_text == original                 # SHADOW leaves the response intact
