"""Frequency x dose arithmetic across OD/BD/TDS/QDS/q8h/q6h."""

from __future__ import annotations

import pytest

from app.rules.extractor import extract


@pytest.mark.parametrize("text,expected_daily_mg", [
    ("paracetamol 500 mg od", 500),
    ("paracetamol 500 mg bd", 1000),
    ("paracetamol 500 mg tds", 1500),
    ("paracetamol 500 mg qds", 2000),
    ("paracetamol 500 mg q8h", 1500),
    ("paracetamol 500 mg q6h", 2000),
    ("paracetamol 1 g bd", 2000),          # unit g -> mg conversion
    ("paracetamol 250 mg four times a day", 1000),
    ("paracetamol 1 g six times daily", 6000),
])
def test_daily_dose(text, expected_daily_mg):
    cands = [c for c in extract(text).candidates if c.drug == "paracetamol"]
    assert cands, "no paracetamol candidate"
    assert cands[0].daily_mg() == expected_daily_mg


def test_per_kg_has_no_absolute_daily():
    (c,) = [c for c in extract("gentamicin 5 mg/kg od").candidates if c.drug == "gentamicin"]
    assert c.per_kg is True
    assert c.daily_mg() is None  # can't compute absolute without weight


def test_unknown_frequency_daily_is_none():
    (c,) = [c for c in extract("paracetamol 500 mg").candidates if c.drug == "paracetamol"]
    assert c.frequency_multiplier is None
    assert c.daily_mg() is None
