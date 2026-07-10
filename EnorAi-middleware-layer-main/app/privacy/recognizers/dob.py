"""Date-of-birth recognizer — date patterns, context-gated.

Clinical notes are full of dates that are NOT dates of birth (admission,
review, specimen dates). To avoid flooding, date patterns carry a LOW base
score (0.3) and only cross the DOB decision threshold (0.5 — see
app/privacy/analyzer.py) when Presidio's context enhancer finds a DOB context
word ("dob", "born", "birth") near the match. This mirrors real clinical
forms, where DOB is always labelled.

Handled formats (eval-set spec): ``dd/mm/yyyy``, ``d Month yyyy``,
``yyyy-mm-dd``. Assumption: two-digit years are not handled (never used on
ZW clinical forms in scope) — documented limitation.
"""

from __future__ import annotations

from presidio_analyzer import Pattern, PatternRecognizer

DOB_PATTERNS = [
    Pattern(name="dob_slash", regex=r"\b\d{1,2}/\d{1,2}/(?:19|20)\d{2}\b", score=0.3),
    Pattern(name="dob_iso", regex=r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b", score=0.3),
    Pattern(
        name="dob_written",
        regex=(
            r"\b\d{1,2}\s+(?:January|February|March|April|May|June|July|"
            r"August|September|October|November|December)\s+(?:19|20)\d{2}\b"
        ),
        score=0.3,
    ),
]


def build() -> PatternRecognizer:
    """PatternRecognizer emitting DOB candidates (context-gated by threshold)."""
    return PatternRecognizer(
        supported_entity="DOB",
        name="zw_dob",
        patterns=DOB_PATTERNS,
        # Presidio's context enhancer matches LEMMAS of surrounding tokens:
        # spaCy lemmatizes "born" -> "bear", so "bear" must be listed or the
        # extremely common "X, born <date>" form never gets boosted (found by
        # eval iteration 1: DOB recall 0.729 with 13/13 misses on that form).
        context=["dob", "born", "bear", "birth", "birthdate", "d.o.b"],
    )
