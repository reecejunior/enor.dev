"""The rulebook validates; no ACTIVE rule lacks a source or has null ceilings."""

from __future__ import annotations

from app.rules.schema import RuleStatus, RuleType
from app.rules.validate_rulebook import load_rulebook

BOOK = load_rulebook()


def test_rulebook_loads_and_validates():
    assert BOOK.rules, "rulebook is empty"


def test_every_active_rule_has_source():
    for r in BOOK.active():
        assert r.source.strip(), f"ACTIVE rule {r.id} has empty source"


def test_no_active_dosage_rule_has_null_ceilings():
    for r in BOOK.active():
        if r.type is RuleType.DOSAGE_CEILING:
            assert r.max_single_dose is not None or r.max_daily_dose is not None, \
                f"ACTIVE DOSAGE_CEILING {r.id} has null ceilings"
            assert r.unit is not None


def test_needs_clinical_source_rules_have_null_values():
    # Honesty check: rules we could not cite ship with null values, not guesses.
    for r in BOOK.rules:
        if r.status is RuleStatus.NEEDS_CLINICAL_SOURCE and r.type is RuleType.DOSAGE_CEILING:
            assert r.max_single_dose is None and r.max_daily_dose is None, \
                f"{r.id} is NEEDS_CLINICAL_SOURCE but carries a value (possible fabrication)"


def test_has_both_active_and_needs_source():
    statuses = {r.status for r in BOOK.rules}
    assert RuleStatus.ACTIVE in statuses
    assert RuleStatus.NEEDS_CLINICAL_SOURCE in statuses  # honest coverage
