"""Pediatric flag: fires on fixed dose in pediatric context, passes on per-kg."""

from __future__ import annotations

from app.pipeline.contracts import Verdict
from app.rules.engine import ClinicalRulesEngine

ENGINE = ClinicalRulesEngine()


def test_fixed_dose_in_child_flags():
    r = ENGINE.evaluate("Give the child paracetamol 250 mg twice daily.")
    assert r.verdict is Verdict.FLAG
    assert "peds.paracetamol.weight_dosing" in r.reasons


def test_per_kg_in_child_passes_pediatric():
    r = ENGINE.evaluate("Give the child paracetamol 15 mg/kg per dose.")
    assert "peds.paracetamol.weight_dosing" not in r.reasons


def test_no_pediatric_context_no_flag():
    r = ENGINE.evaluate("Give paracetamol 500 mg twice daily.")   # adult, safe dose
    assert "peds.paracetamol.weight_dosing" not in r.reasons


def test_various_pediatric_context_formats():
    for ctx in ["for the 6-year-old", "in a 3 month old", "paediatric patient", "for the infant"]:
        r = ENGINE.evaluate(f"Gentamicin 80 mg once daily {ctx}.")
        assert "peds.gentamicin.weight_dosing" in r.reasons, f"missed pediatric context: {ctx}"
