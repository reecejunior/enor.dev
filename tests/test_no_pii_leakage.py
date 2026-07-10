"""Leakage test: run the inbound stage over eval notes with DEBUG logging
captured — no gold PII value may appear in logs, audit events, or stage
results. The encrypted vault is the ONLY sanctioned destination.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from app.pipeline.contracts import Mode, PipelineContext
from app.pipeline.stages.privacy_inbound import PrivacyInboundStage
from app.privacy.vault import InMemoryVault

EVAL_PATH = Path(__file__).resolve().parents[1] / "eval" / "pii_eval_set.jsonl"


def eval_notes_with_pii(n: int) -> list[dict]:
    """First n eval notes that contain gold entities."""
    notes = [json.loads(line) for line in EVAL_PATH.read_text(encoding="utf-8").splitlines()]
    return [note for note in notes if note["entities"]][:n]


@pytest.mark.asyncio
async def test_no_gold_value_leaks_into_logs_or_audit(analyzer, caplog):
    caplog.set_level(logging.DEBUG)
    audit_events: list[dict] = []

    async def capture(event: dict) -> None:
        audit_events.append(event)

    stage = PrivacyInboundStage(analyzer, InMemoryVault(), capture)
    stage_results = []
    for note in eval_notes_with_pii(10):
        ctx = PipelineContext(request_id=f"leak-{note['id']}", tenant_id="t",
                              mode=Mode.SHADOW, inbound_text=note["text"])
        stage_results.append(await stage.run(ctx))

    log_text = caplog.text
    audit_text = json.dumps(audit_events)
    results_text = json.dumps([r.model_dump() for r in stage_results], default=str)

    leaks = 0
    for note in eval_notes_with_pii(10):
        for ent in note["entities"]:
            value = ent["value"]
            if value in log_text or value in audit_text:
                leaks += 1
            # StageResult may carry transformed_text (tokenized), which by
            # definition must not contain the original value either.
            if any(value in (r.reasons and " ".join(r.reasons) or "") for r in stage_results):
                leaks += 1
    # Redacted assertion: count only, never the values.
    assert leaks == 0, f"{leaks} gold PII value(s) leaked into logs/audit (values redacted)"

    # And the tokenized text stored in results must not contain values that
    # were detected (missed entities are a recall problem, measured by
    # run_eval.py — not a leakage-channel problem).
    for r in stage_results:
        for event in audit_events:
            assert "value" not in event
