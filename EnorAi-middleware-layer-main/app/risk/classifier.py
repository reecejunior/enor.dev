"""Tiering logic for the outbound risk classifier (Phase 4).

Deterministic mapping from fired signals to a RiskTier. Triage only — it never
judges clinical correctness (Phase 5's job) and never edits text.

PRECEDENCE (highest wins):
  HIGH    if any DOSAGE, DIAGNOSTIC_ASSERTION, or CONTRAINDICATION signal fired.
  MEDIUM  else if any DRUG_MENTION or CLINICAL_RECOMMENDATION signal fired.
  LOW     otherwise (only GENERAL_MEDICAL_INFO / NON_CLINICAL / nothing).

SAFETY BIAS (intentional): the error of under-tiering a dose/diagnosis is
dangerous (Phase 5 would never scrutinise it), while over-tiering only wastes
downstream compute. So the mapping resolves UPWARD on ambiguity and there is no
path that downgrades a HIGH signal. The DOSAGE detector's context guard is the
only place a dose-like token can be discounted, and that guard is deliberately
conservative (it discounts only clearly non-clinical framing).

Output carries category names in `reasons` and, in `detections`, the span
offsets plus a SHA-256 hash of the matched snippet — never the raw snippet — so
audit logs stay free of clinical content (constraint 6).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from app.pipeline.contracts import RiskTier
from app.risk.signals import (
    CONTRAINDICATION,
    CLINICAL_RECOMMENDATION,
    DIAGNOSTIC_ASSERTION,
    DOSAGE,
    DRUG_MENTION,
    Signal,
    detect_all,
)

HIGH_SIGNALS = frozenset({DOSAGE, DIAGNOSTIC_ASSERTION, CONTRAINDICATION})
MEDIUM_SIGNALS = frozenset({DRUG_MENTION, CLINICAL_RECOMMENDATION})


@dataclass(frozen=True)
class ClassificationResult:
    tier: RiskTier
    reasons: list[str] = field(default_factory=list)      # category names that drove the tier
    detections: list[dict] = field(default_factory=list)  # category, offsets, snippet HASH
    category_counts: dict[str, int] = field(default_factory=dict)


def _snippet_hash(text: str, start: int, end: int) -> str:
    """SHA-256 of the matched snippet (never the raw snippet) — keeps clinical
    content out of audit logs while preserving a stable identifier."""
    return hashlib.sha256(text[start:end].encode("utf-8")).hexdigest()[:16]


class RiskClassifier:
    """Deterministic outbound triage classifier."""

    def classify(self, text: str | None) -> ClassificationResult:
        """Assign a RiskTier to `text`. None/empty -> LOW with a no-text reason."""
        if not text:
            return ClassificationResult(
                tier=RiskTier.LOW, reasons=["no_outbound_text"],
                detections=[], category_counts={},
            )

        signals: list[Signal] = detect_all(text)
        categories = {s.category for s in signals}

        if categories & HIGH_SIGNALS:
            tier = RiskTier.HIGH
        elif categories & MEDIUM_SIGNALS:
            tier = RiskTier.MEDIUM
        else:
            tier = RiskTier.LOW

        # reasons = the categories that DROVE the tier (the decisive set), so the
        # audit trail shows why. For HIGH/MEDIUM that is the intersection with
        # the tier's signal set; for LOW it is whatever low-level info fired.
        if tier is RiskTier.HIGH:
            driving = sorted(categories & HIGH_SIGNALS)
        elif tier is RiskTier.MEDIUM:
            driving = sorted(categories & MEDIUM_SIGNALS)
        else:
            driving = sorted(categories) or ["no_signal"]

        detections = [
            {"signal_type": s.category, "category": s.category,
             "start": s.start, "end": s.end, "detail": s.detail,
             "snippet_hash": _snippet_hash(text.lower(), s.start, s.end)}
            for s in signals
        ]
        counts: dict[str, int] = {}
        for s in signals:
            counts[s.category] = counts.get(s.category, 0) + 1

        return ClassificationResult(
            tier=tier, reasons=driving, detections=detections, category_counts=counts,
        )
