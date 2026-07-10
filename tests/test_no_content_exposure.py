"""THE critical Phase 7 test: prove no raw patient content can reach the
dashboard. (constraint 2)

Three guarantees:
  1. No dashboard module imports the token vault or the detokenizer.
  2. Endpoint responses never contain planted canary patient strings.
  3. The persistence allow-list strips any non-whitelisted (content-bearing)
     key before it can enter the audit store — so content cannot exist to leak.
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.audit.repository import stage_event_row_from_payload
from app.dashboard.api import create_dashboard_app
from app.dashboard.repository import InMemoryDashboardRepository
from tests.dashboard_seed import DASHBOARD_KEY, request_events

# Canary strings that represent raw patient content — must never appear.
CANARIES = ["Tendai Moyo", "63-123456A78", "0772 334 556",
            "give paracetamol 1500 mg four times a day", "John Smith"]

DASHBOARD_PKG = Path(__file__).resolve().parents[1] / "app" / "dashboard"


def test_dashboard_does_not_import_vault_or_detokenizer():
    # Scan IMPORT STATEMENTS only (docstrings may legitimately mention these
    # modules to state that they are NOT used).
    for path in DASHBOARD_PKG.glob("*.py"):
        import_lines = [
            ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()
            if ln.strip().startswith(("import ", "from "))
        ]
        for ln in import_lines:
            low = ln.lower()
            assert "vault" not in low, f"{path.name} imports a vault module: {ln}"
            assert "detokeniz" not in low, f"{path.name} imports the detokenizer: {ln}"


def test_endpoint_responses_contain_no_canary_content():
    events = request_events("r1", pii=2, rules_verdict="block", would_have_blocked=True)
    client = TestClient(create_dashboard_app(InMemoryDashboardRepository(events)))

    bodies = [
        client.get("/dashboard/requests", headers=DASHBOARD_KEY).text,
        client.get("/dashboard/requests/r1", headers=DASHBOARD_KEY).text,
        client.get("/dashboard/overview", headers=DASHBOARD_KEY).text,
    ]
    for body in bodies:
        for canary in CANARIES:
            assert canary not in body, f"canary leaked: {canary!r}"


def test_persistence_allowlist_strips_content_bearing_keys():
    # Even if an upstream payload tried to smuggle content, only whitelisted
    # content-free keys reach the row's `details`.
    payload = {
        "request_id": "r1", "tenant_id": "t", "mode": "shadow",
        "stage_name": "privacy_inbound", "verdict": "pass", "latency_ms": 1.0,
        "entity_counts": {"PERSON": 1},         # allowed
        "raw_prompt": "Tendai Moyo has malaria",  # must be stripped
        "response_text": "give paracetamol 1500 mg",  # must be stripped
        "pii_values": ["63-123456A78"],          # must be stripped
    }
    row = stage_event_row_from_payload(payload)
    dumped = json.dumps(row.details)
    assert "entity_counts" in row.details
    for canary in CANARIES:
        assert canary not in dumped
    assert "raw_prompt" not in row.details
    assert "response_text" not in row.details
    assert "pii_values" not in row.details


def test_would_have_blocked_is_honoured_from_payload():
    payload = {"request_id": "r", "tenant_id": "t", "mode": "shadow",
               "stage_name": "clinical_rules", "verdict": "block", "latency_ms": 0.1,
               "would_have_blocked": True}
    assert stage_event_row_from_payload(payload).would_have_blocked is True
