"""Zimbabwean phone number recognizer.

Pattern sources (eval-set spec formats):
  Mobiles  — +263 7XX XXX XXX  or  07XX XXX XXX
             (Econet 077/078, NetOne 071, Telecel 073; we accept 07[1378]);
             separators: single spaces or nothing.
  Landline — Harare 04-XXXXXX.

Context words ("cell", "phone", "contact", "call") boost confidence.
"""

from __future__ import annotations

from presidio_analyzer import Pattern, PatternRecognizer

ZW_MOBILE_INTL = r"\+263[\s-]?7[1378]\d[\s-]?\d{3}[\s-]?\d{3}"
ZW_MOBILE_LOCAL = r"\b07[1378]\d[\s-]?\d{3}[\s-]?\d{3}\b"
ZW_LANDLINE = r"\b04-\d{6}\b"


def build() -> PatternRecognizer:
    """PatternRecognizer emitting PHONE."""
    return PatternRecognizer(
        supported_entity="PHONE",
        name="zw_phone",
        patterns=[
            Pattern(name="zw_mobile_intl", regex=ZW_MOBILE_INTL, score=0.75),
            Pattern(name="zw_mobile_local", regex=ZW_MOBILE_LOCAL, score=0.7),
            Pattern(name="zw_landline", regex=ZW_LANDLINE, score=0.7),
        ],
        context=["cell", "phone", "contact", "call", "mobile", "landline", "number"],
    )
