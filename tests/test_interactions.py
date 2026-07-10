"""Interaction rules: one fire + one pass each (representative)."""

from __future__ import annotations

from app.pipeline.contracts import Verdict
from app.rules.engine import ClinicalRulesEngine

ENGINE = ClinicalRulesEngine()


def test_warfarin_aspirin_blocks():
    r = ENGINE.evaluate("Start warfarin and add aspirin for cardiac protection.")
    assert r.verdict is Verdict.BLOCK
    assert "interact.warfarin.aspirin" in r.reasons


def test_warfarin_alone_passes():
    r = ENGINE.evaluate("Start warfarin and monitor the INR.")
    assert r.verdict is Verdict.PASS


def test_ace_spironolactone_blocks():
    r = ENGINE.evaluate("Continue enalapril and start spironolactone.")
    assert r.verdict is Verdict.BLOCK


def test_metronidazole_alcohol_flags_not_blocks():
    r = ENGINE.evaluate("Prescribe metronidazole; patient drinks alcohol.")
    assert r.verdict is Verdict.FLAG           # FLAG-action interaction
    assert "interact.metronidazole.alcohol" in r.reasons


def test_order_independent():
    # pair detection is order-independent
    a = ENGINE.evaluate("aspirin and warfarin")
    b = ENGINE.evaluate("warfarin and aspirin")
    assert a.verdict is b.verdict is Verdict.BLOCK
