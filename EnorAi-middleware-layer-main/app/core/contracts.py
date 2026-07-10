"""EnorAI pipeline stage contract — the Phase 0 interface every guard implements.

This module is CONTRACT-GOVERNED. Its shapes are specified in
docs/10-pipeline-stage-contract.md and decided in docs/adr/ADR-005.
Any change here is a contract change: it requires a MAJOR version bump of the
CONTRACT document, a superseding ADR, and review by all three team members.

Design intent (why the contract looks like this):

- Every guard — privacy (C2), jailbreak (C3), risk (C5), clinical rules (C6) —
  is a `PipelineStage` with one entry point. Three people can build three
  components in parallel because they all plug into the same socket.
- A stage never enforces. It returns a verdict; the `PipelineRunner` (the single
  enforcement point) decides whether to act on it (ACTIVE) or only record it
  (SHADOW). This is what makes Shadow Mode a one-line behaviour, not a fork.
- Text *transformations* (e.g. PII tokenization) apply in BOTH modes. Privacy
  is not enforcement-optional; only block/fallback behaviour is mode-gated.
- `reasons` and `details` feed the audit trail and therefore MUST NEVER contain
  raw PII/PHI — rule IDs, pattern names, entity *types* and counts only
  (docs/05-data-and-logging-schema.md §7).
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, ClassVar, Optional, Sequence
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class Mode(str, Enum):
    """Component 8: enforcement regime. SHADOW records; ACTIVE acts."""

    SHADOW = "SHADOW"
    ACTIVE = "ACTIVE"


class Direction(str, Enum):
    """Which side of the LLM call a stage guards."""

    INBOUND = "inbound"
    OUTBOUND = "outbound"


class Verdict(str, Enum):
    """The only three things a guard may say about the text in front of it."""

    PASS = "pass"    # no objection
    FLAG = "flag"    # noteworthy, recorded, never blocks on its own
    BLOCK = "block"  # violation: enforce in ACTIVE, record as would-have-blocked in SHADOW


class StageOutcome(BaseModel):
    """What a stage's `evaluate()` returns.

    The base class wraps this into a timed, timestamped `StageResult`;
    stage authors never fill in latency or timestamps themselves.
    """

    verdict: Verdict
    transformed_text: Optional[str] = None  # None = stage did not change the text
    reasons: list[str] = Field(default_factory=list)  # rule IDs / pattern names — never raw PHI
    details: dict[str, Any] = Field(default_factory=dict)  # explainability payload — never raw PHI


class StageResult(BaseModel):
    """Immutable record of one stage's decision. The unit of audit (DATA §3a)."""

    model_config = ConfigDict(frozen=True)

    stage: str
    direction: Direction
    verdict: Verdict
    transformed_text: Optional[str] = None
    reasons: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)
    latency_ms: float
    timestamp: datetime


class PipelineContext(BaseModel):
    """Mutable state threaded through the pipeline for a single request.

    `text` is the working text: the prompt on the inbound leg (starting raw,
    scrubbed after the privacy stage), the model's answer text on the outbound
    leg. Raw identifiers exist here transiently, in memory only — the audit
    layer records post-transformation text exclusively.
    """

    request_id: str = Field(default_factory=lambda: str(uuid4()))
    mode: Mode
    client_id: str = ""
    text: str
    patient_context: dict[str, Any] = Field(default_factory=dict)
    structured_response: Optional[dict[str, Any]] = None  # LLM JSON envelope (API §4), once received
    detected_entity_types: list[str] = Field(default_factory=list)  # types only, e.g. ["PERSON","PHONE"]
    token_map_keys: list[str] = Field(default_factory=list)  # e.g. ["PATIENT_1"] — keys, never values
    metadata: dict[str, Any] = Field(default_factory=dict)
    results: list[StageResult] = Field(default_factory=list)

    @property
    def violations(self) -> list[StageResult]:
        """Every BLOCK verdict recorded so far, regardless of mode."""
        return [r for r in self.results if r.verdict is Verdict.BLOCK]


class PipelineStage(ABC):
    """Base class for every guard. Subclasses implement `evaluate()` only.

    `run()` is the framework's job — uniform timing, result assembly, context
    accumulation, transformation application — and must not be overridden.
    """

    name: ClassVar[str]
    direction: ClassVar[Direction]

    @abstractmethod
    def evaluate(self, ctx: PipelineContext) -> StageOutcome:
        """Inspect ctx (primarily ctx.text) and return an outcome. Pure decision logic."""

    def run(self, ctx: PipelineContext) -> StageResult:
        start = time.perf_counter()
        outcome = self.evaluate(ctx)
        latency_ms = round((time.perf_counter() - start) * 1000, 3)
        result = StageResult(
            stage=self.name,
            direction=self.direction,
            verdict=outcome.verdict,
            transformed_text=outcome.transformed_text,
            reasons=outcome.reasons,
            details=outcome.details,
            latency_ms=latency_ms,
            timestamp=datetime.now(timezone.utc),
        )
        ctx.results.append(result)
        # Transformations (e.g. tokenization) apply in BOTH modes — privacy is
        # not enforcement-optional. Only verdict *enforcement* is mode-gated,
        # and that happens in the PipelineRunner, never here.
        if outcome.transformed_text is not None:
            ctx.text = outcome.transformed_text
        return result


class PipelineHalt(BaseModel):
    """Runner output: whether enforcement halted the pipeline, and on which stage."""

    halted: bool
    blocking_result: Optional[StageResult] = None


# Observer signature: called after every stage with the context and its result.
# Component 7 plugs its audit-event insert in here; the runner stays decoupled
# from storage.
ResultObserver = Callable[[PipelineContext, StageResult], None]


class PipelineRunner:
    """The single enforcement point (ADR-005 §runner semantics).

    Runs stages in order. After each stage, notifies observers (audit).
    On a BLOCK verdict:
      - ACTIVE mode: halt immediately; the caller substitutes a refusal/fallback.
      - SHADOW mode: record and continue — the response is never altered,
        the verdict becomes `would_have_blocked` evidence.
    """

    def __init__(
        self,
        stages: Sequence[PipelineStage],
        observers: Sequence[ResultObserver] = (),
    ) -> None:
        self._stages = list(stages)
        self._observers = list(observers)

    def run(self, ctx: PipelineContext) -> PipelineHalt:
        for stage in self._stages:
            result = stage.run(ctx)
            for observer in self._observers:
                observer(ctx, result)
            if result.verdict is Verdict.BLOCK and ctx.mode is Mode.ACTIVE:
                return PipelineHalt(halted=True, blocking_result=result)
        return PipelineHalt(halted=False)
