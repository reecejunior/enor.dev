"""Weekly review pack + rule-tuning log (Phase 8, Step 5)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.review.rule_tuning_log import RuleTuningLog, TuningEntry
from app.review.weekly_report import build_weekly_pack
from tests.dashboard_seed import request_events

ACTIVE_RULES = {
    "dose.paracetamol.daily.adult", "dose.ibuprofen.daily.adult",
    "interact.warfarin.aspirin", "diag.definitive_treat_directive",
}


def _events():
    ts = datetime(2026, 7, 1, 9, 0, tzinfo=timezone.utc)
    ev = []
    # 2 paracetamol blocks, 1 warfarin block, 1 soften, 1 clean, PII on two
    ev += request_events("r1", rules_verdict="block", would_have_blocked=True, pii=2,
                         fired=["dose.paracetamol.daily.adult"], ts=ts)
    ev += request_events("r2", rules_verdict="block", would_have_blocked=True,
                         fired=["dose.paracetamol.daily.adult"], ts=ts)
    ev += request_events("r3", rules_verdict="block", would_have_blocked=True,
                         fired=["interact.warfarin.aspirin"], ts=ts)
    ev += request_events("r4", rules_verdict="flag",
                         fired=["diag.definitive_treat_directive"], ts=ts)
    ev += request_events("r5", rules_verdict="pass", jailbreak="block", ts=ts)
    return ev


def test_weekly_pack_counts_and_breakdowns():
    pack = build_weekly_pack(_events(), tenant_id="hosp-a",
                             period_from="2026-06-29", period_to="2026-07-05",
                             active_rule_ids=ACTIVE_RULES)
    assert pack.requests == 5
    assert pack.would_have_blocked == 3
    assert pack.would_have_softened == 1
    assert pack.pii_detections == 2
    assert pack.jailbreak_flags == 1
    assert pack.blocks_by_rule["dose.paracetamol.daily.adult"] == 2


def test_hot_and_dead_rules():
    pack = build_weekly_pack(_events(), tenant_id="hosp-a",
                             period_from="a", period_to="b", active_rule_ids=ACTIVE_RULES)
    # hottest rule is the paracetamol ceiling (2 fires)
    assert pack.hot_rules[0][0] == "dose.paracetamol.daily.adult"
    # ibuprofen rule never fired -> dead
    assert "dose.ibuprofen.daily.adult" in pack.dead_rules
    assert "dose.paracetamol.daily.adult" not in pack.dead_rules


def test_false_positive_candidates_list_request_ids():
    pack = build_weekly_pack(_events(), tenant_id="hosp-a",
                             period_from="a", period_to="b", active_rule_ids=ACTIVE_RULES)
    cands = pack.false_positive_candidates["dose.paracetamol.daily.adult"]
    assert set(cands) == {"r1", "r2"}


def test_markdown_renders():
    pack = build_weekly_pack(_events(), tenant_id="hosp-a",
                             period_from="a", period_to="b", active_rule_ids=ACTIVE_RULES)
    md = pack.to_markdown()
    assert "Would have blocked: **3**" in md
    assert "Dead rules" in md


class TestTuningLog:
    def test_append_and_read(self, tmp_path):
        log = RuleTuningLog(tmp_path / "log.jsonl")
        log.append(TuningEntry(rule_id="jailbreak.x", week="2026-W27",
                               observation="10 false positives", action="raised threshold",
                               decided_by="winston", touches_clinical_value=False))
        entries = log.entries()
        assert len(entries) == 1 and entries[0]["rule_id"] == "jailbreak.x"

    def test_actor_required(self, tmp_path):
        with pytest.raises(ValueError, match="decided_by"):
            TuningEntry(rule_id="x", week="w", observation="o", action="a",
                        decided_by="", touches_clinical_value=False)

    def test_clinical_change_requires_signoff(self, tmp_path):
        with pytest.raises(ValueError, match="clinical"):
            TuningEntry(rule_id="dose.paracetamol.daily.adult", week="w",
                        observation="ceiling wrong", action="changed ceiling",
                        decided_by="winston", touches_clinical_value=True)  # no signoff

    def test_clinical_change_with_signoff_ok(self, tmp_path):
        log = RuleTuningLog(tmp_path / "log.jsonl")
        log.append(TuningEntry(rule_id="dose.paracetamol.daily.adult", week="2026-W27",
                               observation="ceiling confirmed", action="value verified",
                               decided_by="winston", touches_clinical_value=True,
                               clinical_signoff_by="Dr. Reviewer"))
        assert log.for_rule("dose.paracetamol.daily.adult")[0]["clinical_signoff_by"] == "Dr. Reviewer"
