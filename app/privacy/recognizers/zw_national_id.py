"""Zimbabwean national ID recognizer.

Pattern source: Zimbabwe national registration number format
``DD-NNNNNN(N) L DD`` — 2-digit district-of-registration code, 6-7 digits,
one check letter, 2-digit district-of-origin code. Handled variants (exactly
the ones in the eval set spec):

  63-123456A78      hyphenated
  63 123456 A 78    space-separated
  63123456A78       spaceless

No checksum validation is performed (checksum-free by spec); confidence is
boosted by nearby context words ("ID", "national ID", "I.D. number").
"""

from __future__ import annotations

from presidio_analyzer import Pattern, PatternRecognizer

ZW_NATIONAL_ID_REGEX = r"\b\d{2}[-\s]?\d{6,7}\s?[A-Z]\s?\d{2}\b"


def build() -> PatternRecognizer:
    """PatternRecognizer emitting NATIONAL_ID."""
    return PatternRecognizer(
        supported_entity="NATIONAL_ID",
        name="zw_national_id",
        patterns=[Pattern(name="zw_nid", regex=ZW_NATIONAL_ID_REGEX, score=0.7)],
        context=["id", "national", "identity", "registration", "i.d."],
    )
