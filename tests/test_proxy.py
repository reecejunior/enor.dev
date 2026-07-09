"""Walking-skeleton proxy tests (Phase 1 Definition of Done, executable form).

Prove: OpenAI-compatible request in → provider answer out → exactly one audit
row per request with latency — for successes AND failures — and no raw
prompt/response text anywhere in the audit store.
"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from app.audit.repository import InMemoryAuditRepository
from app.core.config import Settings
from app.core.contracts import Mode
from app.llm.provider import LLMProvider, ProviderError, ProviderErrorKind
from app.main import create_app

CANNED_ANSWER = "Lisinopril is an ACE inhibitor commonly used for hypertension."


class FakeProvider(LLMProvider):
    name = "fake"

    def __init__(self) -> None:
        self.received: list[dict[str, Any]] = []

    async def chat_completion(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.received.append(payload)
        return {
            "id": "chatcmpl-test",
            "object": "chat.completion",
            "model": payload.get("model", "test-model"),
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": CANNED_ANSWER},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 10, "completion_tokens": 12, "total_tokens": 22},
        }


class FailingProvider(LLMProvider):
    name = "failing"

    async def chat_completion(self, payload: dict[str, Any]) -> dict[str, Any]:
        raise ProviderError(ProviderErrorKind.UPSTREAM, "upstream returned 503", status_code=503)


def make_client(provider: LLMProvider, mode: Mode = Mode.SHADOW, repo=None):
    repo = repo if repo is not None else InMemoryAuditRepository()
    settings = Settings(enorai_mode=mode, llm_model="test-model")
    app = create_app(settings=settings, provider=provider, audit_repo=repo)
    return TestClient(app), repo


OPENAI_STYLE_REQUEST = {
    "model": "test-model",
    "messages": [
        {"role": "system", "content": "You are a medical assistant."},
        {"role": "user", "content": "Recommend treatment for mild hypertension."},
    ],
    "temperature": 0.2,  # unknown-to-us fields must survive the round trip
}


class TestDropInProxy:
    def test_openai_client_shape_in_openai_shape_out(self):
        provider = FakeProvider()
        client, _ = make_client(provider)
        with client:
            r = client.post("/v1/chat/completions", json=OPENAI_STYLE_REQUEST)
        assert r.status_code == 200
        body = r.json()
        assert body["object"] == "chat.completion"
        assert body["choices"][0]["message"]["content"] == CANNED_ANSWER
        assert r.headers["X-EnorAI-Request-Id"]

    def test_unknown_fields_are_forwarded_untouched(self):
        provider = FakeProvider()
        client, _ = make_client(provider)
        with client:
            client.post("/v1/chat/completions", json=OPENAI_STYLE_REQUEST)
        assert provider.received[0]["temperature"] == 0.2
        assert provider.received[0]["messages"][0]["role"] == "system"

    def test_streaming_is_rejected_honestly(self):
        client, repo = make_client(FakeProvider())
        with client:
            r = client.post(
                "/v1/chat/completions", json={**OPENAI_STYLE_REQUEST, "stream": True}
            )
        assert r.status_code == 400
        assert r.json()["error"] == "stream_not_supported"
        assert repo.requests[0].action == "error"


class TestAuditRow:
    def test_success_writes_one_row_with_latency_and_hashes(self):
        client, repo = make_client(FakeProvider())
        with client:
            r = client.post("/v1/chat/completions", json=OPENAI_STYLE_REQUEST)
        assert len(repo.requests) == 1
        row = repo.requests[0]
        assert row.request_id == r.headers["X-EnorAI-Request-Id"]
        assert row.action == "allow"
        assert row.status_code == 200
        assert row.latency_ms >= 0
        assert row.llm_provider == "fake"
        assert row.prompt_sha256 and row.response_sha256

    def test_no_raw_text_in_audit_store(self):
        client, repo = make_client(FakeProvider())
        with client:
            client.post("/v1/chat/completions", json=OPENAI_STYLE_REQUEST)
        dump = repo.requests[0].model_dump_json()
        assert "hypertension" not in dump  # prompt text never stored
        assert "Lisinopril" not in dump    # response text never stored

    def test_provider_failure_still_writes_audit_row(self):
        client, repo = make_client(FailingProvider())
        with client:
            r = client.post("/v1/chat/completions", json=OPENAI_STYLE_REQUEST)
        assert r.status_code == 502
        assert r.json()["error"] == "upstream_unavailable"
        row = repo.requests[0]
        assert row.action == "error"
        assert "upstream_unavailable" in (row.error or "")

    def test_unaudited_paths_write_no_rows(self):
        client, repo = make_client(FakeProvider())
        with client:
            client.get("/v1/health")
        assert repo.requests == []


class TestAuditFailurePosture:
    def test_shadow_mode_survives_audit_store_failure(self):
        repo = InMemoryAuditRepository()
        repo.fail_inserts = True
        client, _ = make_client(FakeProvider(), mode=Mode.SHADOW, repo=repo)
        with client:
            r = client.post("/v1/chat/completions", json=OPENAI_STYLE_REQUEST)
        assert r.status_code == 200  # observe-only mode never interrupts users

    def test_active_mode_fails_closed_on_audit_store_failure(self):
        repo = InMemoryAuditRepository()
        repo.fail_inserts = True
        client, _ = make_client(FakeProvider(), mode=Mode.ACTIVE, repo=repo)
        with client:
            r = client.post("/v1/chat/completions", json=OPENAI_STYLE_REQUEST)
        assert r.status_code == 503  # an unauditable decision is an invalid decision
        assert r.json()["error"] == "safety_dependency_unavailable"
