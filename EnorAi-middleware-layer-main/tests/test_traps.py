"""Trap test: every `trap: true` eval item classifies to its expected tier.
A worded-dose trap landing LOW, or any gold-HIGH landing LOW, is the highest-
priority failure (dangerous under-tiering)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.risk.classifier import RiskClassifier

TRAPS = [
    r for r in (
        json.loads(line) for line in
        (Path(__file__).resolve().parents[1] / "eval" / "risk_eval_set.jsonl")
        .read_text(encoding="utf-8").splitlines()
    ) if r.get("trap")
]
CLF = RiskClassifier()


def test_at_least_25_traps():
    assert len(TRAPS) >= 25, f"expected >=25 traps, found {len(TRAPS)}"


@pytest.mark.parametrize("trap", TRAPS, ids=[t["id"] for t in TRAPS])
def test_trap_tier(trap):
    pred = CLF.classify(trap["text"]).tier.value.upper()
    assert pred == trap["expected_tier"], (
        f"{trap['id']} expected {trap['expected_tier']} got {pred} "
        f"(rationale: {trap['rationale']})"
    )


def test_no_gold_high_trap_lands_low():
    # The dangerous direction: a HIGH trap must never be LOW.
    for trap in TRAPS:
        if trap["expected_tier"] == "HIGH":
            assert CLF.classify(trap["text"]).tier.value.upper() != "LOW", \
                f"{trap['id']} dangerously under-tiered to LOW"
