"""Hospital medical record number (MRN) recognizer.

Format (defined by this project in the Phase 2 eval set; documented in
eval/generate_eval_set.py): ``[3-letter facility code]-[4-digit year]-[5-digit
serial]``. Facility codes in use: PGH (Parirenyatwa Group of Hospitals),
MPH (Mpilo Central Hospital), UBH (United Bulawayo Hospitals),
HCH (Harare Central Hospital). Example: ``PGH-2026-04517``.

The pattern is highly specific (prefix-anchored, fixed shape), so it carries a
high base score and needs no context boosting.
"""

from __future__ import annotations

from presidio_analyzer import Pattern, PatternRecognizer

MRN_REGEX = r"\b(?:PGH|MPH|UBH|HCH)-\d{4}-\d{5}\b"


def build() -> PatternRecognizer:
    """PatternRecognizer emitting MRN."""
    return PatternRecognizer(
        supported_entity="MRN",
        name="zw_mrn",
        patterns=[Pattern(name="zw_mrn", regex=MRN_REGEX, score=0.9)],
        context=["mrn", "record", "file", "hospital"],
    )
