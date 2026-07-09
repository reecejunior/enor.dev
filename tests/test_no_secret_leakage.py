"""Secrets hardening (Phase 8, Step 4).

Force an error in each secret-using path and assert the secret value never
appears in the surfaced error, logs, tracebacks, or audit; assert the app
refuses to start without required secrets. Secrets covered: VAULT_KEY, LLM API
key, DB credentials, dashboard key.
"""

from __future__ import annotations

import logging

import httpx
import pytest
from fastapi.testclient import TestClient

from app.audit.repository import InMemoryAuditRepository, PostgresAuditRepository
from app.audit.records import RequestAuditRecord
from app.core.config import Settings
from app.core.contracts import Mode
from app.llm.openai_provider import OpenAIProvider
from app.llm.provider import ProviderError

SECRET_LLM_KEY = "sk-CANARY-llm-secret-DO-NOT-LEAK"
SECRET_DB_PW = "CANARY-db-password-DO-NOT-LEAK"
SECRET_VAULT = "CANARY-vault-key-DO-NOT-LEAK"


class TestNoDefaultsAndStartupRefusal:
    def test_vault_key_has_no_default_and_refuses(self):
        from app.privacy.vault import build_fernet
        with pytest.raises(RuntimeError, match="VAULT_KEY"):
            build_fernet("")

    def test_settings_have_no_hardcoded_real_secrets(self):
        s = Settings()
        # placeholder dev values are allowed; real secrets default to empty
        assert s.llm_api_key == ""
        assert s.vault_key == ""


@pytest.mark.asyncio
async def test_llm_api_key_not_in_provider_error(caplog):
    caplog.set_level(logging.DEBUG)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "bad key"})

    provider = OpenAIProvider(base_url="https://x.test/v1", api_key=SECRET_LLM_KEY,
                              default_model="m", max_retries=0,
                              transport=httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as exc:
        await provider.chat_completion({"messages": [{"role": "user", "content": "hi"}]})
    assert SECRET_LLM_KEY not in str(exc.value)
    assert SECRET_LLM_KEY not in caplog.text


def test_db_password_not_surfaced_on_audit_failure(caplog):
    caplog.set_level(logging.DEBUG)
    from app.main import create_app
    from tests.test_api import NullProvider

    # ACTIVE + failing audit -> 503; assert the DB password never reaches the
    # client body or the logs.
    repo = InMemoryAuditRepository()
    repo.fail_inserts = True
    settings = Settings(enorai_mode=Mode.ACTIVE, llm_model="m",
                        audit_db_url=f"postgresql+psycopg://enorai:{SECRET_DB_PW}@h:5432/db")
    app = create_app(settings=settings, provider=NullProvider(), audit_repo=repo)
    with TestClient(app) as client:
        r = client.post("/v1/chat/completions",
                        json={"model": "m", "messages": [{"role": "user", "content": "hi"}]})
    assert SECRET_DB_PW not in r.text
    assert SECRET_DB_PW not in caplog.text


@pytest.mark.asyncio
async def test_db_password_not_in_connection_exception():
    # A real failing DB connection must not echo the password in its exception.
    repo = PostgresAuditRepository(_bad_engine())
    try:
        await repo.insert_request(RequestAuditRecord(
            request_id="r", mode=Mode.SHADOW, endpoint="/x", status_code=200,
            action="allow", latency_ms=1.0))
    except Exception as exc:  # noqa: BLE001
        assert SECRET_DB_PW not in str(exc), "DB password leaked in connection exception"


def _bad_engine():
    from sqlalchemy.ext.asyncio import create_async_engine
    # short connect timeout so a refused/unreachable port fails fast in CI
    return create_async_engine(
        f"postgresql+psycopg://enorai:{SECRET_DB_PW}@127.0.0.1:59999/nope",
        connect_args={"connect_timeout": 2})


def test_dashboard_key_not_leaked_on_401():
    from app.dashboard.api import create_dashboard_app
    from app.dashboard.repository import InMemoryDashboardRepository

    app = create_dashboard_app(InMemoryDashboardRepository())
    with TestClient(app) as client:
        r = client.get("/dashboard/overview")  # no key
    assert r.status_code == 401
    assert "dev-dashboard-key" not in r.text  # configured key never echoed
