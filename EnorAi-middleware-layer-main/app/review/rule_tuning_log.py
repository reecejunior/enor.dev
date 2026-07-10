"""Append-only rule-tuning log (Phase 8, Step 5).

Closes the review loop: shadow data -> review -> a recorded decision -> a rule
change -> measured next week. Each entry records the observation, the action
taken, who decided, and whether the change touches a clinical value (which still
requires the Phase 5 clinical sign-off — this log tracks that it was required and
happened, it does not replace it).

Append-only JSONL so history is never rewritten. Content-free (rule ids,
counts, decisions, actor names).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_LOG = Path(__file__).resolve().parents[2] / "data" / "rule_tuning_log.jsonl"


@dataclass(frozen=True)
class TuningEntry:
    rule_id: str
    week: str                       # ISO week label, e.g. "2026-W27"
    observation: str                # e.g. "caused 60 likely false positives"
    action: str                     # e.g. "raised flag_threshold", "added exception", "escalated"
    decided_by: str                 # actor
    touches_clinical_value: bool    # if True, requires Phase 5 clinical sign-off
    clinical_signoff_by: str | None = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def __post_init__(self) -> None:
        if not self.decided_by.strip():
            raise ValueError("tuning entry requires a non-empty decided_by")
        if self.touches_clinical_value and not (self.clinical_signoff_by or "").strip():
            raise ValueError(
                "a change to a clinical value requires clinical_signoff_by "
                "(Phase 5 sign-off) before it is logged as done"
            )


class RuleTuningLog:
    """Append-only reader/writer over a JSONL file."""

    def __init__(self, path: Path = DEFAULT_LOG) -> None:
        self._path = path
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, entry: TuningEntry) -> None:
        with self._path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")

    def entries(self) -> list[dict]:
        if not self._path.exists():
            return []
        return [json.loads(line) for line in
                self._path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def for_rule(self, rule_id: str) -> list[dict]:
        return [e for e in self.entries() if e.get("rule_id") == rule_id]
