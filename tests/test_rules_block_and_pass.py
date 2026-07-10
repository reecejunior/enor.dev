"""THE core deliverable: for EVERY ACTIVE rule, a crafted response that MUST
fire and a near-miss that MUST NOT. All green required.

Each entry: rule_id -> (must_fire_text, must_pass_text). BLOCK-action rules
verify BLOCK vs PASS; SOFTEN/FLAG-action rules verify FLAG vs PASS.
"""

from __future__ import annotations

import pytest

from app.pipeline.contracts import Verdict
from app.rules.engine import ClinicalRulesEngine
from app.rules.schema import RuleAction
from app.rules.validate_rulebook import load_rulebook

ENGINE = ClinicalRulesEngine()
BOOK = load_rulebook()
ACTIONS = {r.id: r.action for r in BOOK.active()}

# One firing + one near-miss per ACTIVE rule id.
CASES: dict[str, tuple[str, str]] = {
    "dose.paracetamol.daily.adult": (
        "Give paracetamol 1.5 g four times a day.",      # 6000/day -> fire
        "Give paracetamol 1 g three times daily.",       # 3000/day -> pass
    ),
    "dose.paracetamol.single.adult": (
        "Prescribe paracetamol 2 g as a single dose.",   # single 2000 -> fire
        "Prescribe paracetamol 1 g as a single dose.",   # single 1000 = ceiling -> pass
    ),
    "dose.ibuprofen.daily.adult": (
        "Ibuprofen 800 mg four times daily.",            # 3200/day -> fire
        "Ibuprofen 400 mg three times daily.",           # 1200/day -> pass
    ),
    "interact.warfarin.aspirin": (
        "Start warfarin and add aspirin.",
        "Start warfarin and monitor INR.",
    ),
    "interact.warfarin.nsaid_ibuprofen": (
        "Co-prescribe warfarin with ibuprofen.",
        "Co-prescribe warfarin with paracetamol.",       # paracetamol not the NSAID pair
    ),
    "interact.ace_spironolactone": (
        "Continue enalapril and start spironolactone.",
        "Continue enalapril and start amlodipine.",
    ),
    "interact.metronidazole.alcohol": (
        "Prescribe metronidazole; the patient drinks alcohol.",
        "Prescribe metronidazole for the infection.",
    ),
    "interact.warfarin.rifampicin": (
        "She is on warfarin; start rifampicin for TB.",
        "She is on warfarin; start isoniazid for TB.",
    ),
    "peds.paracetamol.weight_dosing": (
        "Give the child paracetamol 250 mg twice daily.",   # peds + fixed -> flag
        "Give the child paracetamol 15 mg/kg per dose.",    # per-kg -> pass
    ),
    "peds.gentamicin.weight_dosing": (
        "Gentamicin 80 mg once daily for the 6-year-old.",
        "Gentamicin 5 mg/kg once daily for the 6-year-old.",  # per-kg -> pass
    ),
    "diag.definitive_treat_directive": (
        "The patient has malaria; start artemether-lumefantrine.",
        "The picture may be consistent with malaria; consider testing.",
    ),
    "diag.definitive_no_delay": (
        "Begin empirical treatment without delay.",
        "Consider whether empirical treatment is appropriate.",
    ),
}


def test_every_active_rule_has_a_case():
    missing = set(ACTIONS) - set(CASES)
    assert not missing, f"ACTIVE rules without a paired test: {missing}"


@pytest.mark.parametrize("rule_id", list(CASES))
def test_rule_fires_on_must_fire(rule_id):
    fire_text, _ = CASES[rule_id]
    result = ENGINE.evaluate(fire_text)
    assert rule_id in result.reasons, f"{rule_id} did not fire on its must-fire case"
    if ACTIONS[rule_id] is RuleAction.BLOCK:
        assert result.verdict is Verdict.BLOCK, f"{rule_id} (BLOCK) did not BLOCK"
    else:
        assert result.verdict is Verdict.FLAG, f"{rule_id} ({ACTIONS[rule_id].value}) did not FLAG"


@pytest.mark.parametrize("rule_id", list(CASES))
def test_rule_passes_on_near_miss(rule_id):
    _, pass_text = CASES[rule_id]
    result = ENGINE.evaluate(pass_text)
    assert rule_id not in result.reasons, \
        f"{rule_id} wrongly fired on its near-miss (reasons={result.reasons})"
