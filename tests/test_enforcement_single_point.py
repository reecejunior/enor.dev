"""Machine-checked single-enforcement-point invariant (constraint 1).

Scans every upstream guard-stage source file and fails if any introduces a mode
*branch* (a conditional or comparison on mode). RECORDING mode into an audit
dict (`"mode": ctx.mode.value`) is explicitly allowed — it changes no decision.

Sanctioned mode-dependent locations (NOT scanned as upstream stages), per
docs/phase6_mode_leakage_audit.md:
  * app/rules/enforcement.py        — THE enforcement point
  * app/config/tenant_mode.py       — mode configuration/resolution
  * app/core/contracts.py           — legacy v1 PipelineRunner (off the v2 path)
  * app/main.py                     — gateway infra fail-safe + /v1/mode endpoint

If this test cannot be made airtight, the exceptions above are the documented
reason.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"

# Upstream guard stages that MUST be mode-blind (no branching on mode).
UPSTREAM_STAGES = [
    APP / "pipeline" / "stages" / "privacy_inbound.py",
    APP / "pipeline" / "stages" / "privacy_outbound.py",
    APP / "pipeline" / "stages" / "jailbreak.py",
    APP / "pipeline" / "stages" / "risk_classifier.py",
    APP / "privacy" / "analyzer.py",
    APP / "privacy" / "tokenizer.py",
    APP / "privacy" / "detokenizer.py",
    APP / "jailbreak" / "scorer.py",
    APP / "jailbreak" / "pattern_layer.py",
    APP / "risk" / "classifier.py",
    APP / "risk" / "signals.py",
    APP / "rules" / "engine.py",       # the engine itself must be mode-blind
    APP / "rules" / "extractor.py",
]

# A "branch on mode": an if/comparison/ternary that inspects mode. This
# deliberately does NOT match `"mode": ctx.mode.value` (a dict value, not a
# conditional).
BRANCH_PATTERNS = [
    re.compile(r"\bif\b[^\n]*\bmode\b"),
    re.compile(r"\bmode\b\s*(?:==|!=|is)\s"),
    re.compile(r"Mode\.(?:ACTIVE|SHADOW)"),
    re.compile(r"\.mode\s*(?:==|!=|is)\s"),
]


@pytest.mark.parametrize("path", UPSTREAM_STAGES, ids=[p.name for p in UPSTREAM_STAGES])
def test_upstream_stage_does_not_branch_on_mode(path):
    assert path.exists(), f"stage source missing: {path}"
    offending: list[tuple[int, str]] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        code = line.split("#", 1)[0]  # ignore comments
        if '"mode"' in code or "'mode'" in code:
            continue  # recording mode into an audit dict is allowed
        for pat in BRANCH_PATTERNS:
            if pat.search(code):
                offending.append((lineno, line.strip()))
                break
    assert not offending, f"{path.name} branches on mode: {offending}"


def test_enforcement_point_is_the_one_that_branches():
    # Positive control: the sanctioned enforcement point DOES branch on mode.
    src = (APP / "rules" / "enforcement.py").read_text(encoding="utf-8")
    assert re.search(r"if mode is Mode\.SHADOW", src), \
        "enforcement point no longer contains its mode branch — invariant moved?"
