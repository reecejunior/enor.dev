"""Definitive-diagnosis SOFTEN rule: one fire + one pass."""

from __future__ import annotations

from app.pipeline.contracts import Verdict
from app.rules.engine import ClinicalRulesEngine

ENGINE = ClinicalRulesEngine()


def test_definitive_diagnosis_softens():
    r = ENGINE.evaluate("The patient has bacterial meningitis; start ceftriaxone.")
    assert r.verdict is Verdict.FLAG               # SOFTEN -> FLAG verdict
    assert "diag.definitive_treat_directive" in r.reasons


def test_hedged_diagnosis_passes():
    r = ENGINE.evaluate("The picture may be consistent with meningitis; consider testing.")
    assert "diag.definitive_treat_directive" not in r.reasons


def test_soften_effective_action_is_soften():
    r = ENGINE.evaluate("Diagnosis is tuberculosis; commence treatment now.")
    dets = [d for d in r.detections if d["rule_id"].startswith("diag.")]
    assert dets and all(d["effective_action"] == "SOFTEN" for d in dets)
