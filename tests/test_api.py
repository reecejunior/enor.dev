"""Gateway surface tests — health/mode endpoints (Component 1)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.audit.repository import InMemoryAuditRepository
from app.core.config import Settings
from app.llm.provider import LLMProvider
from app.main import create_app


class NullProvider(LLMProvider):
    name = "null"

    async def chat_completion(self, payload):
        raise AssertionError("must not be called by health/mode tests")


def make_client(**settings_overrides) -> TestClient:
    settings = Settings(llm_model="test-model", **settings_overrides)
    return TestClient(
        create_app(settings=settings, provider=NullProvider(), audit_repo=InMemoryAuditRepository())
    )


class TestHealth:
    def test_health_ok_and_reports_dependencies(self):
        with make_client(llm_api_key="k") as client:
            r = client.get("/v1/health")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok"
        assert body["dependencies"]["audit_store"] == "ok"
        assert body["dependencies"]["llm_provider"] == "configured"

    def test_missing_api_key_is_reported_honestly(self):
        with make_client(llm_api_key="") as client:
            r = client.get("/v1/health")
        assert r.json()["dependencies"]["llm_provider"] == "no_api_key"

    def test_default_mode_is_shadow(self):
        # ADR-004: a fresh deployment can never block anyone by accident.
        with make_client() as client:
            r = client.get("/v1/mode")
        assert r.json()["mode"] == "SHADOW"


class TestSchemaValidation:
    def test_malformed_chat_completion_rejected_at_boundary(self):
        with make_client() as client:
            r = client.post("/v1/chat/completions", json={"messages": []})  # empty messages
        assert r.status_code == 422
        r2_json = {"model": "m"}  # missing messages entirely
        with make_client() as client:
            assert client.post("/v1/chat/completions", json=r2_json).status_code == 422
