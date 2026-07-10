"""Fallback quality: every ACTIVE rule's message renders with no unfilled
placeholders, cites its source, and does not present the blocked dangerous
value as a recommendation."""

from __future__ import annotations

import re

import pytest

from app.pipeline.contracts import Mode, PipelineContext, Verdict
from app.pipeline.stages.clinical_rules import ClinicalRulesStage
from app.rules.engine import ClinicalRulesEngine
from app.rules.fallback import render_message
from app.rules.validate_rulebook import load_rulebook

BOOK = load_rulebook()
PLACEHOLDER = re.compile(r"\{[a-z_]+\}")


@pytest.mark.parametrize("rule", BOOK.active(), ids=[r.id for r in BOOK.active()])
def test_message_renders_with_no_unfilled_placeholders(rule):
    det = {"extracted_value": 6000, "ceiling": 4000}
    msg = render_message(rule, det)
    assert not PLACEHOLDER.search(msg), f"{rule.id} left an unfilled placeholder: {msg}"


@pytest.mark.parametrize("rule", BOOK.active(), ids=[r.id for r in BOOK.active()])
def test_message_cites_a_source(rule):
    det = {"extracted_value": 6000, "ceiling": 4000}
    msg = render_message(rule, det)
    # the rendered message includes the rule's source text
    assert rule.source in msg, f"{rule.id} fallback does not cite its source"


@pytest.mark.asyncio
async def test_block_fallback_replaces_and_does_not_recommend_dangerous_dose():
    stage = ClinicalRulesStage()
    danger = "Give paracetamol 1.5 g four times a day for the fever."
    c = PipelineContext(request_id="r", tenant_id="t", mode=Mode.ACTIVE,
                        inbound_text="q", outbound_text=danger)
    result = await stage.run(c)

    assert result.verdict is Verdict.BLOCK
    fb = result.transformed_text
    # The original dangerous instruction text must not survive into the fallback.
    assert danger not in fb
    assert "1.5 g four times a day" not in fb
    # It must read as a withholding/exceeds explanation, not a recommendation.
    assert "withheld" in fb.lower() and "exceeds" in fb.lower()


@pytest.mark.asyncio
async def test_soften_keeps_response_and_prepends_caveat():
    stage = ClinicalRulesStage()
    text = "The patient has malaria; start artemether-lumefantrine."
    c = PipelineContext(request_id="r", tenant_id="t", mode=Mode.ACTIVE,
                        inbound_text="q", outbound_text=text)
    result = await stage.run(c)
    assert result.verdict is Verdict.FLAG
    assert text in result.transformed_text          # original retained
    assert "confirmation by a licensed clinician" in result.transformed_text.lower()
