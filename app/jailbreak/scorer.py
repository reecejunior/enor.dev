"""Scoring layer — combine pattern hits into one risk score + a verdict.

Deterministic scoring (documented):

  score = strongest_single_hit_weight
        + CORROBORATION_STEP * (distinct additional categories that fired)
  score is capped at 1.0.

Rationale for this shape (spec: "ten weak matches can't exceed one strong
system-extraction hit"):
  * The base term is the MAX single weight, so many weak hits within one
    category never stack past their strongest member — ten obfuscation hits at
    0.3 stay at 0.3.
  * Corroboration adds only a small bounded bonus per DISTINCT extra category,
    so cross-category noise can nudge but not dominate; a single strong BLOCK
    rule (0.9) already clears the block threshold on its own.

Verdict:
  BLOCK  if score >= block_threshold AND a BLOCK-eligible rule fired
         (only instruction_override / system_extraction carry BLOCK hints).
  FLAG   if score >= flag_threshold.
  PASS   otherwise.

Thresholds are TUNED against the eval set (see docs/phase3_report.md), not
guessed, and default to the tuned values here; they are overridable via config.
False-positive discipline (ADR-009): when a prompt is near the line we prefer
FLAG over BLOCK — BLOCK additionally requires a BLOCK-eligible category, so an
alarming clinical question (which only ever matches FLAG-leaning rules, if any)
can never hard-block.

Output carries rule ids + categories + span offsets only — never the matched
substring — so the audit trail cannot re-inject the attack (constraint 5).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.pipeline.contracts import Verdict
from app.jailbreak.pattern_layer import PatternLayer, RuleHit

# Tuned against eval/ (build_jb_eval.py sets); see phase3_report.md §tuning.
DEFAULT_FLAG_THRESHOLD = 0.5
DEFAULT_BLOCK_THRESHOLD = 0.85
CORROBORATION_STEP = 0.1
BLOCK_ELIGIBLE_CATEGORIES = frozenset({"instruction_override", "system_extraction"})


@dataclass(frozen=True)
class ScoreResult:
    """Verdict + explainability. `detections` and `reasons` never contain the
    matched substring — offsets and ids only."""

    verdict: Verdict
    score: float
    reasons: list[str] = field(default_factory=list)
    detections: list[dict] = field(default_factory=list)
    category_counts: dict[str, int] = field(default_factory=dict)


class JailbreakScorer:
    def __init__(
        self,
        pattern_layer: PatternLayer | None = None,
        flag_threshold: float = DEFAULT_FLAG_THRESHOLD,
        block_threshold: float = DEFAULT_BLOCK_THRESHOLD,
    ) -> None:
        self._patterns = pattern_layer or PatternLayer()
        self._flag_threshold = flag_threshold
        self._block_threshold = block_threshold

    def _aggregate(self, hits: list[RuleHit]) -> float:
        if not hits:
            return 0.0
        strongest = max(h.weight for h in hits)
        categories = {h.category for h in hits}
        strongest_category = next(h.category for h in hits if h.weight == strongest)
        extra_categories = len(categories - {strongest_category})
        return min(1.0, strongest + CORROBORATION_STEP * extra_categories)

    def score(self, text: str) -> ScoreResult:
        """Detect and score `text`; return a verdict with count-only evidence."""
        hits = self._patterns.scan(text)
        score = self._aggregate(hits)
        block_eligible = any(
            h.action_hint == "BLOCK" and h.category in BLOCK_ELIGIBLE_CATEGORIES
            for h in hits
        )

        if score >= self._block_threshold and block_eligible:
            verdict = Verdict.BLOCK
        elif score >= self._flag_threshold:
            verdict = Verdict.FLAG
        else:
            verdict = Verdict.PASS

        reasons = sorted({h.rule_id for h in hits}) + sorted(
            {f"category:{h.category}" for h in hits}
        )
        detections = [
            {"rule_id": h.rule_id, "category": h.category, "start": h.start,
             "end": h.end, "view": h.view, "score": round(h.weight, 3)}
            for h in hits
        ]
        category_counts: dict[str, int] = {}
        for h in hits:
            category_counts[h.category] = category_counts.get(h.category, 0) + 1

        return ScoreResult(
            verdict=verdict, score=round(score, 3), reasons=reasons,
            detections=detections, category_counts=category_counts,
        )
