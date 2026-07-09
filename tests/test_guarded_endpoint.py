"""HTTP integration of the guarded pipeline on /v1/chat/completions (Phase 8).
Proves the wiring maps the guarded outcome to the response, including
fail-closed over HTTP."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.audit.repository import InMemoryAuditRepository
from app.core.config import Settings
from app.core.contracts import Mode as CoreMode
from app.pipeline.failures import Chaos
from app.pipeline.runner import GuardedProxy
from app.privacy.vault import InMemoryVault
from tests.test_fail_closed import FakeProvider


def _client(analyzer, mode=CoreMode.ACTIVE, chaos_points=None):
    provider = FakeProvider()
    proxy = GuardedProxy(analyzer=analyzer, vault=InMemoryVault(), provider=provider,
                         chaos=Chaos(set(chaos_points or [])))
    settings = Settings(enorai_mode=mode, llm_model="m", pipeline_enabled=True)
    app = create_app_for_test(settings, provider, proxy)
    return TestClient(app), provider


def create_app_for_test(settings, provider, proxy):
    from app.main import create_app
    return create_app(settings=settings, provider=provider,
                      audit_repo=InMemoryAuditRepository(), guarded_proxy=proxy)


REQ = {"model": "m", "messages": [
    {"role": "user", "content": "Patient Tendai Moyo has a fever, advise please."}]}


@pytest.mark.asyncio
async def test_guarded_happy_path_scrubs_and_delivers(analyzer):
    client, provider = _client(analyzer)
    with client:
        r = client.post("/v1/chat/completions", json=REQ, headers={"x-client-id": "hosp-a"})
    assert r.status_code == 200
    # PII must not have reached the model
    import json as _j
    assert "Tendai Moyo" not in _j.dumps(provider.calls)


@pytest.mark.asyncio
async def test_guarded_fail_closed_over_http(analyzer):
    client, provider = _client(analyzer, chaos_points=["pii_analyzer"])
    with client:
        r = client.post("/v1/chat/completions", json=REQ)
    assert r.status_code == 503
    assert r.json()["error"] == "safety_dependency_unavailable"
    assert provider.calls == []  # privacy failure -> LLM never called
