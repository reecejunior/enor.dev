"""Enforcement point + Mode handling (Phase 5).

The engine produces a TRUE, mode-independent verdict. This module decides what
is actually EMITTED, reading ctx.mode:

  ACTIVE:
    BLOCK  -> transformed_text = block fallback (dangerous response replaced)
    FLAG   -> transformed_text = caveat(s) prepended to the retained response
              (SOFTEN rules and FLAG-action rules that carry a caveat message)
    PASS   -> transformed_text = None (unchanged)
  SHADOW:
    verdict + reasons recorded IDENTICALLY, but transformed_text is ALWAYS None
    (the response passes untouched) and would_have_blocked is set.

Discipline (constraint 6): SHADOW and ACTIVE run the identical engine/extractor
path — the ONLY difference is whether the injector's output is applied. This is
what makes shadow-mode evidence valid; proven by tests/test_shadow_active_parity.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.pipeline.contracts import Mode, Verdict
from app.rules.engine import EngineResult
from app.rules.fallback import FallbackInjector


@dataclass(frozen=True)
class EnforcementOutcome:
    """What is emitted. `verdict`, `would_have_blocked`, `would_have_softened`
    are IDENTICAL in both modes (they describe the true decision). Only
    `transformed_text` (applied text change) and `applied` differ by mode."""

    verdict: Verdict            # the true engine verdict — identical in both modes
    transformed_text: str | None
    would_have_blocked: bool    # decision fact — identical in both modes
    would_have_softened: bool   # decision fact — identical in both modes
    applied: bool               # True only in ACTIVE when a change was applied


# THE single mode-dependent function in the system (constraint 1). Every other
# stage is mode-blind; see docs/phase6_mode_leakage_audit.md. The decision facts
# it returns are identical in both modes — SHADOW simply does not APPLY them.
def enforce(result: EngineResult, mode: Mode, outbound_text: str | None,
            injector: FallbackInjector) -> EnforcementOutcome:
    """Apply mode to the engine's true verdict; return what to emit.

    Decision facts (verdict, would_have_blocked, would_have_softened) are
    computed identically regardless of mode; SHADOW returns them with no text
    change, ACTIVE additionally applies the fallback/caveat. This identity is
    what makes shadow-mode audit a valid predictor of active-mode behaviour.
    """
    would_have_blocked = result.verdict is Verdict.BLOCK
    would_have_softened = any(
        d["effective_action"] == "SOFTEN" for d in result.detections
    )

    if mode is Mode.SHADOW:
        # Observe only: never alter the response, whatever the verdict.
        return EnforcementOutcome(result.verdict, None, would_have_blocked,
                                  would_have_softened, applied=False)

    # ACTIVE: apply the injector.
    transformed: str | None = None
    if result.verdict is Verdict.BLOCK:
        block_dets = [d for d in result.detections if d["effective_action"] == "BLOCK"]
        transformed = injector.build_block_text(block_dets)
    elif result.verdict is Verdict.FLAG:
        caveat_dets = [d for d in result.detections
                       if d["effective_action"] in ("SOFTEN", "FLAG")]
        if caveat_dets and outbound_text is not None:
            transformed = injector.build_soften_text(caveat_dets, outbound_text)

    return EnforcementOutcome(result.verdict, transformed, would_have_blocked,
                              would_have_softened, applied=transformed is not None)
