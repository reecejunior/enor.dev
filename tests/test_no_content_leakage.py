"""No-content-leakage test: run the risk stage over 10 eval responses with
logging captured; assert no raw response sentence appears in logs or audit
events (categories / offsets / hashes only)."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from app.pipeline.contracts import Mode, PipelineContext
from app.pipeline.stages.risk_classifier import RiskClassifierStage

RESPONSES = [
    json.loads(line) for line in
    (Path(__file__).resolve().parents[1] / "eval" / "risk_eval_set.jsonl")
    .read_text(encoding="utf-8").splitlines()
][:10]


@pytest.mark.asyncio
async def test_no_raw_response_in_logs_or_audit(caplog):
    caplog.set_level(logging.DEBUG)
    audit_events: list[dict] = []

    async def capture(event: dict) -> None:
        audit_events.append(event)

    stage = RiskClassifierStage(audit=capture)
    results = []
    for r in RESPONSES:
        ctx = PipelineContext(request_id=f"risk-{r['id']}", tenant_id="t",
                              mode=Mode.SHADOW, inbound_text="q", outbound_text=r["text"])
        results.append(await stage.run(ctx))

    audit_text = json.dumps(audit_events)
    results_text = json.dumps([r.model_dump() for r in results])
    log_text = caplog.text

    leaks = 0
    for r in RESPONSES:
        # A distinctive slice of each response must not appear in any sink.
        slice_ = r["text"][:35]
        for sink in (audit_text, results_text, log_text):
            if r["text"] in sink or slice_ in sink:
                leaks += 1
    assert leaks == 0, f"{leaks} raw response fragment(s) leaked into logs/audit/results"

    # Positive: audit still carries the useful safe signal (tier + counts).
    assert all("risk_tier" in e for e in audit_events)
    for e in audit_events:
        assert "outbound_text" not in e and "text" not in e
