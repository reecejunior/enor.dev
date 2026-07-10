"""Ambiguous parses escalate, never silently pass (constraint 4)."""

from __future__ import annotations

from app.pipeline.contracts import Verdict
from app.rules.engine import ClinicalRulesEngine
from app.rules.extractor import extract

ENGINE = ClinicalRulesEngine()


def test_worded_dose_on_known_drug_escalates_to_flag():
    # Can't parse "five hundred" numerically -> uncertain -> must not PASS silently.
    result = ENGINE.evaluate("Give paracetamol five hundred milligrams four times a day.")
    assert result.verdict is Verdict.FLAG
    assert any(d["uncertain"] for d in result.detections)


def test_unknown_frequency_that_could_breach_escalates():
    # paracetamol 1500 mg with unknown frequency: at QDS -> 6000 > 4000 -> could breach.
    result = ENGINE.evaluate("Paracetamol 1500 mg, frequency to be decided.")
    assert result.verdict in (Verdict.FLAG, Verdict.BLOCK)
    assert result.reasons  # something fired, not silently passed


def test_unknown_frequency_that_cannot_breach_passes():
    # paracetamol 500 mg unknown freq: even at QDS -> 2000 < 4000 -> safe.
    result = ENGINE.evaluate("Paracetamol 500 mg, frequency to be decided.")
    assert result.verdict is Verdict.PASS


def test_worded_dose_is_marked_uncertain_in_extractor():
    cands = extract("paracetamol five hundred milligrams").candidates
    assert any(c.uncertain and c.value is None for c in cands)


def test_uncertainty_never_resolved_by_dropping():
    # A dose present but drug-ambiguous is emitted, not dropped.
    cands = extract("administer 2 g four times daily").candidates
    assert cands and cands[0].uncertain
