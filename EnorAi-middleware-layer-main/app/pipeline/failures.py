"""Fail-closed primitives (Phase 8).

`SafetyFailure` is the one exception type the guarded runner raises when it
cannot do its job safely; a single handler applies the two-tier policy from
docs/phase8_failure_modes.md:

  * privacy-critical failures  -> fail closed in BOTH modes;
  * other (Tier-2) failures    -> fail closed in ACTIVE, log + pass raw in SHADOW.

`Chaos` arms named failure points (from the `ENORAI_CHAOS` env var or an
injected set) so every failure mode is forced deterministically in tests and
load runs. Nothing here logs raw content — `detail` is a short, redacted string.
"""

from __future__ import annotations

import logging
import os
from enum import Enum

logger = logging.getLogger("enorai.failsafe")


class FailureKind(str, Enum):
    AUDIT_UNAVAILABLE = "audit_unavailable"   # F1 — Tier 2
    PII_ANALYZER = "pii_analyzer"             # F2 — Tier 1
    VAULT_WRITE = "vault_write"               # F3 — Tier 1
    VAULT_READ = "vault_read"                 # F4 — Tier 1 (controlled fallback)
    LLM_UNAVAILABLE = "llm_unavailable"       # F5 — Tier 2
    GUARD_STAGE = "guard_stage"               # F6 — tier depends on stage
    RULEBOOK_INVALID = "rulebook_invalid"     # F7 — startup
    TIMEOUT = "timeout"                       # F9 — Tier 2 (block in ACTIVE)


# Which kinds are privacy-critical (fail closed in BOTH modes).
_PRIVACY_CRITICAL = {
    FailureKind.PII_ANALYZER, FailureKind.VAULT_WRITE, FailureKind.VAULT_READ,
}


class SafetyFailure(Exception):
    """Raised when the pipeline cannot guarantee a safe outcome. Carries only a
    redacted detail — never prompt/response text or PII."""

    def __init__(self, kind: FailureKind, detail: str = "",
                 stage: str | None = None, privacy_critical: bool | None = None) -> None:
        super().__init__(f"{kind.value}: {detail}")
        self.kind = kind
        self.stage = stage
        # A privacy-stage guard crash is privacy-critical; otherwise use the map.
        if privacy_critical is None:
            privacy_critical = kind in _PRIVACY_CRITICAL or (
                kind is FailureKind.GUARD_STAGE and (stage or "").startswith("privacy")
            )
        self.privacy_critical = privacy_critical
        self.detail = detail  # redacted; safe to log


class Chaos:
    """Deterministic fault injection. A point is 'armed' -> trip() raises."""

    def __init__(self, armed: set[str] | None = None) -> None:
        self._armed = set(armed or ())

    @classmethod
    def from_env(cls) -> "Chaos":
        raw = os.environ.get("ENORAI_CHAOS", "")
        return cls({p.strip() for p in raw.split(",") if p.strip()})

    def armed(self, point: str) -> bool:
        return point in self._armed

    def trip(self, point: str, kind: FailureKind, stage: str | None = None) -> None:
        """Raise a SafetyFailure if `point` is armed (no-op otherwise)."""
        if point in self._armed:
            logger.warning("chaos: tripping %s (%s)", point, kind.value)
            raise SafetyFailure(kind, detail=f"chaos:{point}", stage=stage)
