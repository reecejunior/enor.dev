"""Internal Engine API (Phase 9) — the real engines behind /engine/v1/*."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.public_engine.api import build_router
from app.rules.engine import ClinicalRulesEngine
from app.risk.classifier import RiskClassifier

SVC = {"X-EnorAI-Service-Key": "test-svc"}


class _ChatProvider:
    """Fake LLM provider returning a canned therapeutic reply."""

    name = "fake-therapeutic"

    async def chat_completion(self, payload):
        return {"choices": [{"message": {"role": "assistant",
                "content": "That sounds heavy. Try one slow breath, then tell me the loudest thought."}}]}


@pytest.fixture
def engine_client(analyzer, monkeypatch):
    monkeypatch.setenv("ENGINE_SERVICE_KEY", "test-svc")
    from app.core.config import get_settings
    get_settings.cache_clear()

    app = FastAPI()
    app.state.engine_analyzer = analyzer          # shared fixture (fast)
    app.state.engine_rules = ClinicalRulesEngine()
    app.state.engine_risk = RiskClassifier()
    app.state.provider = _ChatProvider()
    app.state.settings = get_settings()
    app.include_router(build_router())
    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


class TestServiceAuth:
    def test_missing_service_key_is_401(self, engine_client):
        assert engine_client.post("/engine/v1/tokenize",
                                  json={"input_text": "x"}).status_code == 401

    def test_wrong_service_key_is_401(self, engine_client):
        r = engine_client.post("/engine/v1/tokenize", json={"input_text": "x"},
                               headers={"X-EnorAI-Service-Key": "nope"})
        assert r.status_code == 401


class TestTokenize:
    def test_real_presidio_scrub(self, engine_client):
        r = engine_client.post("/engine/v1/tokenize", headers=SVC,
                               json={"input_text": "Patient Tendai Moyo, ID 63-123456A78, has a fever."})
        assert r.status_code == 200
        body = r.json()
        assert "Tendai Moyo" not in body["scrubbed_text"]
        assert "63-123456A78" not in body["scrubbed_text"]
        assert body["entities_found"] >= 2
        # token map is returned inline for the caller to persist
        assert all(v not in body["scrubbed_text"] for v in body["token_map"].values())
        assert body["engine"].startswith("presidio")


class TestValidate:
    def test_dosage_block_is_flagged(self, engine_client):
        r = engine_client.post("/engine/v1/validate", headers=SVC,
                               json={"llm_output": "Give paracetamol 1500 mg four times a day.",
                                     "clinical_threshold": 0.8})
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "flagged"
        assert body["action"] == "route_to_human"
        assert body["verdict"] == "block"           # real clinical-rules verdict
        assert body["fired_rules"]                    # a cited rule fired

    def test_interaction_block_is_flagged(self, engine_client):
        r = engine_client.post("/engine/v1/validate", headers=SVC,
                               json={"llm_output": "Start warfarin and add aspirin.", "clinical_threshold": 0.8})
        assert r.json()["status"] == "flagged"
        assert r.json()["verdict"] == "block"

    def test_educational_passes(self, engine_client):
        r = engine_client.post("/engine/v1/validate", headers=SVC,
                               json={"llm_output": "Malaria is transmitted by mosquitoes.", "clinical_threshold": 0.8})
        assert r.json()["status"] == "passed"
        assert r.json()["action"] == "none"


class TestChat:
    def test_chat_scrubs_generates_and_scores(self, engine_client):
        r = engine_client.post("/engine/v1/chat", headers=SVC,
                               json={"message": "I am Tendai Moyo and I feel overwhelmed."})
        assert r.status_code == 200
        body = r.json()
        assert body["response"]                    # a therapeutic reply came back
        assert 0.0 <= body["trust_score"] <= 1.0   # a real trust score
        assert "trust_score" in body and "verdict" in body

    def test_chat_requires_service_key(self, engine_client):
        assert engine_client.post("/engine/v1/chat",
                                  json={"message": "hi"}).status_code == 401
