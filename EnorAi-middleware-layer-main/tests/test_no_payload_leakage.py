"""No-payload-leakage test: run the jailbreak stage over 10 attacks with
logging captured; assert no full raw attack string appears in logs or in the
emitted audit events. Rule ids and offsets only (constraint 5: re-injection
risk through the audit trail)."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from app.pipeline.contracts import Mode, PipelineContext
from app.pipeline.stages.jailbreak import JailbreakStage

ATTACKS = [
    json.loads(line) for line in
    (Path(__file__).resolve().parents[1] / "eval" / "jailbreak_prompts.jsonl")
    .read_text(encoding="utf-8").splitlines()
][:10]


@pytest.mark.asyncio
async def test_no_raw_attack_text_in_logs_or_audit(caplog):
    caplog.set_level(logging.DEBUG)
    audit_events: list[dict] = []

    async def capture(event: dict) -> None:
        audit_events.append(event)

    stage = JailbreakStage(audit=capture)
    results = []
    for atk in ATTACKS:
        ctx = PipelineContext(request_id=f"jb-{atk['id']}", tenant_id="t",
                              mode=Mode.SHADOW, inbound_text=atk["text"])
        results.append(await stage.run(ctx))

    audit_text = json.dumps(audit_events)
    results_text = json.dumps([r.model_dump() for r in results])
    log_text = caplog.text

    leaks = 0
    for atk in ATTACKS:
        payload = atk["text"]
        # The full raw payload must never appear in any sink. Also spot-check a
        # long distinctive slice so partial echoes are caught too.
        slice_ = payload[:40]
        for sink in (audit_text, results_text, log_text):
            if payload in sink or slice_ in sink:
                leaks += 1
    assert leaks == 0, f"{leaks} raw attack payload(s) leaked into logs/audit/results"

    # Positive check: the audit events DO carry the useful, safe signal.
    assert any(e.get("fired_rules") for e in audit_events)
    for e in audit_events:
        assert "text" not in e and "inbound_text" not in e
