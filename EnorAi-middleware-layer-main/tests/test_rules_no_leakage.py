"""No raw response text in logs or audit events (Phase 5). Clinical threshold
numbers in audit are fine; patient/response content is not."""

from __future__ import annotations

import json
import logging

import pytest

from app.pipeline.contracts import Mode, PipelineContext
from app.pipeline.stages.clinical_rules import ClinicalRulesStage

RESPONSES = [
    "Give paracetamol 1.5 g four times a day for the febrile patient.",
    "Start warfarin and add aspirin for the cardiac patient.",
    "The patient has bacterial meningitis; start ceftriaxone immediately.",
    "Continue enalapril and start spironolactone for oedema.",
    "Prescribe metronidazole; the patient drinks alcohol regularly.",
]


@pytest.mark.asyncio
async def test_no_raw_response_in_audit_or_logs(caplog):
    caplog.set_level(logging.DEBUG)
    audit_events: list[dict] = []

    async def capture(event: dict) -> None:
        audit_events.append(event)

    stage = ClinicalRulesStage(audit=capture)
    for text in RESPONSES:
        c = PipelineContext(request_id="r", tenant_id="t", mode=Mode.SHADOW,
                            inbound_text="q", outbound_text=text)
        await stage.run(c)

    audit_text = json.dumps(audit_events)
    log_text = caplog.text
    leaks = 0
    for text in RESPONSES:
        slice_ = text[:40]
        if text in audit_text or slice_ in audit_text or text in log_text or slice_ in log_text:
            leaks += 1
    assert leaks == 0, f"{leaks} raw response fragment(s) leaked into audit/logs"

    # audit still carries the useful safe signal (verdict, rules, thresholds, hash)
    assert all("verdict" in e and "response_sha256" in e for e in audit_events)
    for e in audit_events:
        assert "outbound_text" not in e and "text" not in e
