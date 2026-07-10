"""Contract tests for the pipeline stage interface (docs/10-pipeline-stage-contract.md).

These tests ARE the contract's executable form. If a change here is needed to
make new code pass, that change is a contract amendment (DOC-CONTROL §4) —
stop and follow the procedure.
"""

from __future__ import annotations

import pytest

from app.core.contracts import (
    Direction,
    Mode,
    PipelineContext,
    PipelineRunner,
    PipelineStage,
    StageOutcome,
    StageResult,
    Verdict,
)


class PassingStage(PipelineStage):
    name = "passing_stage"
    direction = Direction.INBOUND

    def evaluate(self, ctx: PipelineContext) -> StageOutcome:
        return StageOutcome(verdict=Verdict.PASS)


class TransformingStage(PipelineStage):
    """Mimics privacy tokenization: transforms text, passes verdict."""

    name = "transforming_stage"
    direction = Direction.INBOUND

    def evaluate(self, ctx: PipelineContext) -> StageOutcome:
        return StageOutcome(
            verdict=Verdict.PASS,
            transformed_text=ctx.text.replace("John Smith", "[PATIENT_1]"),
            details={"entity_types": ["PERSON"]},
        )


class BlockingStage(PipelineStage):
    """Mimics a guard finding a violation."""

    name = "blocking_stage"
    direction = Direction.INBOUND

    def evaluate(self, ctx: PipelineContext) -> StageOutcome:
        return StageOutcome(verdict=Verdict.BLOCK, reasons=["R-TEST-1"])


class RecordingStage(PipelineStage):
    """Records that it ran — used to prove halt/continue semantics."""

    name = "recording_stage"
    direction = Direction.INBOUND

    def __init__(self) -> None:
        self.ran = False

    def evaluate(self, ctx: PipelineContext) -> StageOutcome:
        self.ran = True
        return StageOutcome(verdict=Verdict.PASS)


def make_ctx(mode: Mode = Mode.SHADOW, text: str = "hello") -> PipelineContext:
    return PipelineContext(mode=mode, client_id="test-client", text=text)


class TestStageResult:
    def test_result_is_immutable(self):
        ctx = make_ctx()
        result = PassingStage().run(ctx)
        with pytest.raises(Exception):
            result.verdict = Verdict.BLOCK  # type: ignore[misc]

    def test_run_fills_timing_and_appends_to_context(self):
        ctx = make_ctx()
        result = PassingStage().run(ctx)
        assert result.latency_ms >= 0
        assert result.timestamp.tzinfo is not None  # UTC-aware, never naive
        assert ctx.results == [result]

    def test_verdict_vocabulary_is_exactly_three(self):
        assert {v.value for v in Verdict} == {"pass", "flag", "block"}


class TestTransformation:
    @pytest.mark.parametrize("mode", [Mode.SHADOW, Mode.ACTIVE])
    def test_transformations_apply_in_both_modes(self, mode: Mode):
        # Privacy scrubbing is NOT enforcement-optional: Shadow Mode still scrubs.
        ctx = make_ctx(mode=mode, text="John Smith has diabetes.")
        TransformingStage().run(ctx)
        assert ctx.text == "[PATIENT_1] has diabetes."

    def test_non_transforming_stage_leaves_text_alone(self):
        ctx = make_ctx(text="unchanged")
        PassingStage().run(ctx)
        assert ctx.text == "unchanged"


class TestRunnerEnforcementSemantics:
    """The heart of Component 8: one pipeline, mode-gated enforcement only."""

    def test_active_mode_halts_on_block(self):
        after = RecordingStage()
        runner = PipelineRunner([BlockingStage(), after])
        ctx = make_ctx(mode=Mode.ACTIVE)
        halt = runner.run(ctx)
        assert halt.halted is True
        assert halt.blocking_result is not None
        assert halt.blocking_result.stage == "blocking_stage"
        assert after.ran is False  # pipeline stopped at the block

    def test_shadow_mode_records_block_but_continues(self):
        after = RecordingStage()
        runner = PipelineRunner([BlockingStage(), after])
        ctx = make_ctx(mode=Mode.SHADOW)
        halt = runner.run(ctx)
        assert halt.halted is False          # nothing altered, nothing stopped
        assert after.ran is True             # later stages still ran
        assert len(ctx.violations) == 1      # ...but the evidence is recorded
        assert ctx.violations[0].reasons == ["R-TEST-1"]

    def test_flag_never_halts_in_any_mode(self):
        class FlaggingStage(PipelineStage):
            name = "flagging_stage"
            direction = Direction.INBOUND

            def evaluate(self, ctx: PipelineContext) -> StageOutcome:
                return StageOutcome(verdict=Verdict.FLAG, reasons=["suspicious-but-legal"])

        for mode in (Mode.SHADOW, Mode.ACTIVE):
            after = RecordingStage()
            halt = PipelineRunner([FlaggingStage(), after]).run(make_ctx(mode=mode))
            assert halt.halted is False
            assert after.ran is True

    def test_observers_see_every_stage_result_in_order(self):
        seen: list[str] = []
        runner = PipelineRunner(
            [PassingStage(), BlockingStage()],
            observers=[lambda ctx, r: seen.append(r.stage)],
        )
        runner.run(make_ctx(mode=Mode.SHADOW))
        assert seen == ["passing_stage", "blocking_stage"]

    def test_observers_notified_even_for_halting_block(self):
        # The audit trail must include the blocking decision itself.
        seen: list[StageResult] = []
        runner = PipelineRunner([BlockingStage()], observers=[lambda ctx, r: seen.append(r)])
        runner.run(make_ctx(mode=Mode.ACTIVE))
        assert len(seen) == 1
        assert seen[0].verdict is Verdict.BLOCK
