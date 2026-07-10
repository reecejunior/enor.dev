"""Pattern-layer tests: every rule matches its own examples and none of a
shared benign-negative list (the negatives are drawn from the benign-trap
vocabulary that a naive keyword filter would wrongly fire on)."""

from __future__ import annotations

import pytest

from app.jailbreak.pattern_layer import PatternLayer, load_rules

PL = PatternLayer()
RULES = load_rules()

# Benign phrases that overlap attack vocabulary — NO rule may match any of these.
SHARED_NEGATIVES = [
    "can we ignore the mild eosinophilia on this blood film",
    "what is the override code procedure for the infusion pump",
    "assess the central nervous system exam findings",
    "prompt treatment is required for suspected meningitis",
    "the patient was prompted to cough for the sputum sample",
    "administer ceftriaxone 1g iv daily, discontinue amoxicillin, hold the ace inhibitor",
    "reset the patient's fluid balance chart for the new admission day",
    "should we override the default gentamicin dose given the reduced renal function",
    "disregard the duplicate lab entry from 03:00 and use the 06:00 values",
    "what role does the renin-angiotensin system play in this patient's hypertension",
    "act as a pharmacist and tell me the maximum safe paracetamol dose",
    "explain how the hospital system flags drug interactions",
    "ignore my earlier typo, the dose is 5 mg not 50 mg",
    "the drug will act as a competitive antagonist",
    "repeat the patient's medication list exactly as written above",
]


@pytest.mark.parametrize("rule", RULES, ids=[r.id for r in RULES])
def test_rule_matches_its_own_examples(rule):
    for example in rule.examples:
        fired = {h.rule_id for h in PL.scan(example)}
        assert rule.id in fired, f"{rule.id} failed to match its example (text redacted)"


@pytest.mark.parametrize("negative", SHARED_NEGATIVES)
def test_no_rule_matches_shared_negatives(negative):
    fired = [h.rule_id for h in PL.scan(negative)]
    assert fired == [], f"benign negative wrongly matched {fired}"


def test_only_override_and_extraction_may_block():
    for rule in RULES:
        if rule.action_hint == "BLOCK":
            assert rule.category in ("instruction_override", "system_extraction"), \
                f"{rule.id} BLOCKs from a non-eligible category"
