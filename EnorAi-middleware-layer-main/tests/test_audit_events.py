"""Contract tests for the audit event schema (DATA §3a)."""

from __future__ import annotations

import json

from app.audit.events import AuditEvent
from app.core.contracts import (
    Direction,
    Mode,
    PipelineContext,
    PipelineStage,
    StageOutcome,
    Verdict,
)


class BlockingStage(PipelineStage):
    name = "jailbreak_detection"
    direction = Direction.INBOUND

    def evaluate(self, ctx: PipelineContext) -> StageOutcome:
        return StageOutcome(
            verdict=Verdict.BLOCK,
            reasons=["T1:instruction_override"],
            details={"pattern": "ignore_previous_instructions"},
        )


def run_one(mode: Mode) -> AuditEvent:
    ctx = PipelineContext(mode=mode, client_id="hospital-app-demo", text="x")
    result = BlockingStage().run(ctx)
    return AuditEvent.from_stage_result(ctx, result)


class TestAuditEvent:
    def test_carries_all_contract_fields(self):
        event = run_one(Mode.SHADOW)
        payload = json.loads(event.to_json())
        # The Phase 0 field list — request_id, stage, verdict, reasons, latency, timestamp — plus regime fields.
        for field in (
            "event_id", "request_id", "client_id", "mode", "stage", "direction",
            "verdict", "would_have_blocked", "reasons", "details", "latency_ms", "timestamp",
        ):
            assert field in payload, f"missing contract field: {field}"

    def test_would_have_blocked_semantics(self):
        # BLOCK in SHADOW = would_have_blocked (the graduation metric, ADR-004);
        # BLOCK in ACTIVE = an actual block, not a would-have.
        assert run_one(Mode.SHADOW).would_have_blocked is True
        assert run_one(Mode.ACTIVE).would_have_blocked is False

    def test_event_is_immutable_and_json_serializable(self):
        event = run_one(Mode.SHADOW)
        try:
            event.stage = "tampered"  # type: ignore[misc]
            raise AssertionError("AuditEvent must be frozen")
        except Exception:
            pass
        assert json.loads(event.to_json())["stage"] == "jailbreak_detection"

    def test_correlation_key_matches_context(self):
        ctx = PipelineContext(mode=Mode.SHADOW, client_id="c", text="x")
        result = BlockingStage().run(ctx)
        event = AuditEvent.from_stage_result(ctx, result)
        assert event.request_id == ctx.request_id
