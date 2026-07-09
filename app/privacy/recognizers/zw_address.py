"""Zimbabwean street address / suburb recognizer.

Two patterns:

1. Street address grammar (mirrors the documented eval-set format):
   ``<1-4 digit no> <Name Words> <Street|St|Road|Rd|Avenue|Ave|Drive|Close|
   Crescent|Lane>, <Suburb>[, <City>]`` — the trailing comma segments (max 2,
   1-2 capitalized words each) are included in the span so the whole address
   is redacted as one unit.
2. Bare suburb mentions, from the deny-list in
   ``app/privacy/data/zw_suburbs.txt`` (Mbare, Avondale, Nkulumane, ...).
   City names alone are deliberately NOT matched — a city is not identifying.

Assumption (stated per spec): free-form addresses that don't follow the
number-street-type grammar (e.g. "the blue house behind the church, Domboshava")
are not caught — recorded as a limitation in docs/phase2_report.md. Raw spaCy
LOCATION output is dropped by the analyzer because its fragment spans can't
meet the >=80% overlap bar and would double-count with these patterns.
"""

from __future__ import annotations

from pathlib import Path

from presidio_analyzer import Pattern, PatternRecognizer

SUBURB_FILE = Path(__file__).resolve().parents[1] / "data" / "zw_suburbs.txt"

STREET_ADDRESS_REGEX = (
    r"\b\d{1,4}\s+(?:[A-Z][A-Za-z']+\s+){0,3}"
    r"(?:Street|St|Road|Rd|Avenue|Ave|Drive|Close|Crescent|Lane)"
    r"(?:,\s*[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)?){0,2}"
)


def load_suburbs() -> list[str]:
    """Suburb deny-list from zw_suburbs.txt."""
    return [
        line.strip()
        for line in SUBURB_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def build_street() -> PatternRecognizer:
    """PatternRecognizer emitting ADDRESS for full street addresses."""
    return PatternRecognizer(
        supported_entity="ADDRESS",
        name="zw_street_address",
        # 0.9 (> spaCy's flat 0.85): many ZW streets are named after people
        # (Samora Machel, Josiah Tongogara); the full-address grammar must
        # out-rank a PERSON tag on the street-name words in overlap resolution.
        patterns=[Pattern(name="zw_street", regex=STREET_ADDRESS_REGEX, score=0.9)],
        context=["resides", "address", "stays", "home", "lives"],
    )


def build_suburb() -> PatternRecognizer:
    """Deny-list PatternRecognizer emitting ADDRESS for bare suburb mentions."""
    return PatternRecognizer(
        supported_entity="ADDRESS",
        name="zw_suburbs_deny_list",
        deny_list=load_suburbs(),
        deny_list_score=0.6,
    )
