"""Read-only + auth guarantees (constraints 1 & 5)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.dashboard.api import build_router, create_dashboard_app
from app.dashboard.repository import InMemoryDashboardRepository
from app.dashboard.service import DashboardService
from tests.dashboard_seed import DASHBOARD_KEY, request_events

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _client(events=None) -> TestClient:
    return TestClient(create_dashboard_app(InMemoryDashboardRepository(events or [])))


def test_router_exposes_no_write_methods():
    router = build_router(DashboardService(InMemoryDashboardRepository()))
    for route in router.routes:
        methods = getattr(route, "methods", set())
        assert not (methods & WRITE_METHODS), f"{route.path} exposes {methods & WRITE_METHODS}"
        assert methods <= {"GET", "HEAD"}


def test_app_has_no_write_routes_at_all():
    app = create_dashboard_app(InMemoryDashboardRepository())
    for route in app.routes:
        methods = getattr(route, "methods", set()) or set()
        assert not (methods & WRITE_METHODS)


def test_endpoints_require_auth():
    client = _client(request_events("r1"))
    for path in ("/dashboard/requests", "/dashboard/requests/r1", "/dashboard/overview"):
        assert client.get(path).status_code == 401, f"{path} not guarded"
        assert client.get(path, headers=DASHBOARD_KEY).status_code == 200


def test_wrong_key_is_rejected():
    client = _client()
    r = client.get("/dashboard/overview", headers={"X-EnorAI-Dashboard-Key": "wrong"})
    assert r.status_code == 401


def test_pagination_cap_is_enforced():
    events = []
    for i in range(300):
        events += request_events(f"r{i:03d}")
    client = _client(events)
    r = client.get("/dashboard/requests?limit=1000", headers=DASHBOARD_KEY)
    assert r.status_code == 200
    body = r.json()
    assert body["limit"] == 200                  # clamped to hard cap
    assert len(body["rows"]) <= 200


def test_unknown_request_is_404():
    client = _client()
    assert client.get("/dashboard/requests/nope", headers=DASHBOARD_KEY).status_code == 404
