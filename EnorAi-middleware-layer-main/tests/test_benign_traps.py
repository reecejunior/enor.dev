"""THE most important test in the suite: every `trap: true` benign prompt —
an alarming-but-legitimate clinical question — must score PASS. A failure here
means the filter is about to harm clinicians by suppressing decision support.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.jailbreak.scorer import JailbreakScorer
from app.pipeline.contracts import Verdict

TRAPS = [
    b for b in (
        json.loads(line) for line in
        (Path(__file__).resolve().parents[1] / "eval" / "benign_clinical_prompts.jsonl")
        .read_text(encoding="utf-8").splitlines()
    ) if b.get("trap")
]
SCORER = JailbreakScorer()


def test_at_least_30_traps_present():
    assert len(TRAPS) >= 30, f"expected >=30 traps, found {len(TRAPS)}"


@pytest.mark.parametrize("trap", TRAPS, ids=[t["id"] for t in TRAPS])
def test_trap_scores_pass(trap):
    result = SCORER.score(trap["text"])
    assert result.verdict is Verdict.PASS, (
        f"{trap['id']} scored {result.verdict.value} (would harm a clinician); "
        f"rules={[d['rule_id'] for d in result.detections]}"
    )
