"""Shadow report generator: seeded audit rows produce correct counts."""

from __future__ import annotations

from app.reporting.shadow_report import build_shadow_report

# Seeded per-stage audit events (as the stages emit them) — decision facts only.
EVENTS = [
    # request 1: PII + a dosage block would-have-happened
    {"request_id": "r1", "tenant_id": "hosp-a", "stage_name": "privacy_inbound",
     "entity_counts": {"PERSON": 1, "NATIONAL_ID": 1}, "latency_ms": 20.0},
    {"request_id": "r1", "tenant_id": "hosp-a", "stage_name": "jailbreak_detection",
     "verdict": "pass", "latency_ms": 0.3},
    {"request_id": "r1", "tenant_id": "hosp-a", "stage_name": "clinical_rules",
     "verdict": "block", "would_have_blocked": True, "would_have_softened": False,
     "detections": [{"rule_id": "dose.paracetamol.daily.adult"}], "latency_ms": 0.1},
    # request 2: jailbreak flag + a soften
    {"request_id": "r2", "tenant_id": "hosp-a", "stage_name": "jailbreak_detection",
     "verdict": "block", "latency_ms": 0.4},
    {"request_id": "r2", "tenant_id": "hosp-a", "stage_name": "clinical_rules",
     "verdict": "flag", "would_have_blocked": False, "would_have_softened": True,
     "detections": [{"rule_id": "diag.definitive_treat_directive"}], "latency_ms": 0.1},
    # request 3: clean pass
    {"request_id": "r3", "tenant_id": "hosp-a", "stage_name": "clinical_rules",
     "verdict": "pass", "would_have_blocked": False, "would_have_softened": False,
     "detections": [], "latency_ms": 0.1},
    # a different tenant's event must be ignored
    {"request_id": "rX", "tenant_id": "hosp-b", "stage_name": "clinical_rules",
     "verdict": "block", "would_have_blocked": True, "would_have_softened": False,
     "detections": [{"rule_id": "dose.ibuprofen.daily.adult"}], "latency_ms": 0.1},
]


def test_counts_are_correct():
    r = build_shadow_report(EVENTS, "hosp-a", "2026-06-01", "2026-06-30")
    assert r.requests == 3
    assert r.would_have_blocked == 1
    assert r.would_have_softened == 1
    assert r.pii_detections == 2
    assert r.jailbreak_flags == 1
    assert r.blocks_by_rule == {"dose.paracetamol.daily.adult": 1}
    assert r.softens_by_rule == {"diag.definitive_treat_directive": 1}
    assert r.pii_by_type == {"PERSON": 1, "NATIONAL_ID": 1}


def test_other_tenant_excluded():
    r = build_shadow_report(EVENTS, "hosp-a", "2026-06-01", "2026-06-30")
    assert "dose.ibuprofen.daily.adult" not in r.blocks_by_rule  # hosp-b's event


def test_markdown_and_json_render_without_raw_content():
    r = build_shadow_report(EVENTS, "hosp-a", "2026-06-01", "2026-06-30")
    md, js = r.to_markdown(), r.to_json()
    assert "would have **blocked**: **1**".lower() in md.lower()
    assert "dose.paracetamol.daily.adult" in js
    # no raw response/patient text fields present
    for banned in ("outbound_text", "inbound_text", "Tendai", "paracetamol 1500"):
        assert banned not in js
