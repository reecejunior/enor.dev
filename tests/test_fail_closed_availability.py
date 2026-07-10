"""The documented flip side of fail-closed (Phase 8): what the client receives
when a safety dependency fails, so the hospital's experience is defined, not
accidental. Also F7 (rulebook) and F8 (secrets) startup refusals."""

from __future__ import annotations

import pytest

from app.pipeline.contracts import Mode
from app.pipeline.failures import Chaos
from app.pipeline.runner import GuardedProxy
from app.pipeline.startup_checks import StartupError, verify_active_ready, verify_secrets
from app.privacy.vault import InMemoryVault
from tests.test_fail_closed import FakeProvider, payload_of


async def _fail(analyzer, point):
    proxy = GuardedProxy(analyzer=analyzer, vault=InMemoryVault(),
                         provider=FakeProvider(), chaos=Chaos({point}))
    return await proxy.process(request_id="r", tenant_id="t", mode=Mode.ACTIVE,
                               prompt="Patient needs advice.",
                               upstream_payload=payload_of("Patient needs advice."))


@pytest.mark.asyncio
class TestClientExperience:
    async def test_failclosed_is_a_clean_controlled_response(self, analyzer):
        res = await _fail(analyzer, "audit_write")
        assert res.http_status == 503
        assert res.body == {"error": "safety_dependency_unavailable", "failure": "audit_unavailable"}
        # no stack trace, no internal detail, no secret material in the body
        body = str(res.body)
        assert "Traceback" not in body and "Error:" not in body

    async def test_privacy_failclosed_has_safe_message(self, analyzer):
        res = await _fail(analyzer, "pii_analyzer")
        assert res.http_status == 503
        assert res.body["error"] == "safety_dependency_unavailable"

    async def test_detokenize_fallback_is_human_readable(self, analyzer):
        proxy = GuardedProxy(analyzer=analyzer, vault=_failing_read_vault(),
                             provider=FakeProvider(), chaos=Chaos())
        res = await proxy.process(request_id="r", tenant_id="t", mode=Mode.ACTIVE,
                                  prompt="Patient needs advice.",
                                  upstream_payload=payload_of("Patient needs advice."))
        msg = res.body["choices"][0]["message"]["content"]
        assert "retry" in msg.lower()  # actionable, not a bare error


def _failing_read_vault() -> InMemoryVault:
    v = InMemoryVault()
    v.fail_load = True
    return v


class TestStartupRefusals:
    def test_active_starts_with_valid_nonempty_rulebook(self):
        verify_active_ready(Mode.ACTIVE)  # real rulebook has 12 ACTIVE rules -> ok

    def test_shadow_tolerates_empty_rulebook(self, monkeypatch):
        import app.pipeline.startup_checks as sc

        class _Empty:
            def active(self):
                return []
        monkeypatch.setattr(sc, "load_rulebook", lambda: _Empty(), raising=False)
        # patch the imported name inside the function scope
        monkeypatch.setattr("app.rules.validate_rulebook.load_rulebook", lambda: _Empty())
        verify_active_ready(Mode.SHADOW)  # permitted (observe-only)

    def test_active_refuses_empty_rulebook(self, monkeypatch):
        class _Empty:
            def active(self):
                return []
        monkeypatch.setattr("app.rules.validate_rulebook.load_rulebook", lambda: _Empty())
        with pytest.raises(StartupError, match="zero ACTIVE"):
            verify_active_ready(Mode.ACTIVE)

    def test_active_refuses_malformed_rulebook(self, monkeypatch):
        def boom():
            raise ValueError("bad yaml")
        monkeypatch.setattr("app.rules.validate_rulebook.load_rulebook", boom)
        with pytest.raises(StartupError, match="invalid"):
            verify_active_ready(Mode.ACTIVE)

    def test_secrets_required_when_privacy_enabled(self):
        with pytest.raises(RuntimeError, match="VAULT_KEY"):
            verify_secrets(privacy_enabled=True, vault_key="")

    def test_secrets_ok_with_key(self):
        from cryptography.fernet import Fernet
        verify_secrets(privacy_enabled=True, vault_key=Fernet.generate_key().decode())
