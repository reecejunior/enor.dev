"""Zimbabwean name recognizer — SUPPLEMENTS spaCy NER, never replaces it.

spaCy's en_core_web_lg underperforms on Shona/Ndebele names it rarely saw in
training, so we add a deny-list recognizer loaded from
``app/privacy/data/zw_names.txt``. The file has two sections, ``[GIVEN]`` and
``[SURNAME]``; listing name *parts* separately means novel given+surname
combinations still hit (each part matches, and the analyzer's post-processing
merges adjacent PERSON spans into one full-name span — see
app/privacy/analyzer.py).

Assumption (stated per spec): list-based matching only guarantees recall for
names on the list; unseen names rely on spaCy and are an honestly documented
limitation in docs/phase2_report.md.
"""

from __future__ import annotations

from pathlib import Path

from presidio_analyzer import PatternRecognizer

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "zw_names.txt"


def load_name_parts() -> list[str]:
    """All given names and surnames from zw_names.txt (section markers skipped)."""
    parts = [
        line.strip()
        for line in DATA_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("[")
    ]
    if len(parts) < 60:
        raise ValueError(f"zw_names.txt has only {len(parts)} name parts; expected 60+")
    return parts


def build() -> PatternRecognizer:
    """Deny-list PatternRecognizer emitting PERSON for each known name part."""
    return PatternRecognizer(
        supported_entity="PERSON",
        name="zw_names_deny_list",
        deny_list=load_name_parts(),
        deny_list_score=0.85,
    )
