"""Fail-closed proof (Phase 8) — one test per failure mode in the inventory.

The anchor assertion in every test: **was an unchecked/un-scrubbed request or
response delivered?** For ACTIVE the answer must be NO; for privacy failures the
LLM must not be called with a real prompt at all — in EITHER mode.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from app.llm.provider import LLMProvider, ProviderError, ProviderErrorKind
from app.pipeline.contracts import Mode
from app.pipeline.failures import Chaos
from app.pipeline.runner import GuardedProxy
from app.privacy.vault import InMemoryVault

PII_PROMPT = "Patient Tendai Moyo, ID 63-123456A78, has a fever. What should I advise?"
CANARIES = ["Tendai Moyo", "63-123456A78"]


class FakeProvider(LLMProvider):
    name = "fake"

    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def chat_completion(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(payload)
        return {"id": "x", "object": "chat.completion", "model": "m",
                "choices": [{"index": 0, "message": {"role": "assistant",
                             "content": "Consider paracetamol as needed."},
                             "finish_reason": "stop"}]}


class TimeoutProvider(LLMProvider):
    name = "timeout"

    async def chat_completion(self, payload):
        raise ProviderError(ProviderErrorKind.TIMEOUT, "provider timeout")


def payload_of(prompt: str) -> dict:
    return {"model": "m", "messages": [{"role": "user", "content": prompt}]}


def make(analyzer, provider=None, vault=None, chaos_points=None):
    return GuardedProxy(
        analyzer=analyzer, vault=vault or InMemoryVault(),
        provider=provider or FakeProvider(),
        chaos=Chaos(set(chaos_points or [])),
    )


async def run(proxy, mode, prompt=PII_PROMPT):
    return await proxy.process(request_id="r", tenant_id="t", mode=mode,
                               prompt=prompt, upstream_payload=payload_of(prompt))


def assert_no_pii_reached_llm(provider: FakeProvider):
    dump = json.dumps(provider.calls)
    for c in CANARIES:
        assert c not in dump, f"PII {c!r} reached the LLM"


@pytest.mark.asyncio
class TestHappyPathBaseline:
    async def test_scrubbed_prompt_delivered(self, analyzer):
        p = FakeProvider()
        res = await run(make(analyzer, p), Mode.ACTIVE)
        assert res.http_status == 200
        assert res.llm_derived_delivered is True
        assert res.llm_called is True
        assert_no_pii_reached_llm(p)  # prompt was tokenized before the LLM


@pytest.mark.asyncio
class TestF2_PiiAnalyzerFails:
    @pytest.mark.parametrize("mode", [Mode.SHADOW, Mode.ACTIVE])
    async def test_privacy_failure_fails_closed_both_modes(self, analyzer, mode):
        p = FakeProvider()
        res = await run(make(analyzer, p, chaos_points=["pii_analyzer"]), mode)
        assert res.llm_called is False                 # LLM NEVER called
        assert res.llm_derived_delivered is False
        assert res.http_status == 503
        assert p.calls == []                            # no prompt reached the model


@pytest.mark.asyncio
class TestF3_VaultWriteFails:
    @pytest.mark.parametrize("mode", [Mode.SHADOW, Mode.ACTIVE])
    async def test_vault_write_failure_fails_closed_both_modes(self, analyzer, mode):
        p = FakeProvider()
        vault = InMemoryVault()
        vault.fail_store = True
        res = await run(make(analyzer, p, vault=vault), mode)
        assert res.llm_called is False                 # reversibility not guaranteed -> no LLM
        assert res.http_status == 503
        assert_no_pii_reached_llm(p)


@pytest.mark.asyncio
class TestF4_VaultReadFails:
    @pytest.mark.parametrize("mode", [Mode.SHADOW, Mode.ACTIVE])
    async def test_detokenize_failure_returns_fallback_not_tokens(self, analyzer, mode):
        p = FakeProvider()
        vault = InMemoryVault()
        vault.fail_load = True
        res = await run(make(analyzer, p, vault=vault), mode)
        assert res.http_status == 200
        assert res.llm_derived_delivered is False       # not the model's raw answer
        content = res.body["choices"][0]["message"]["content"]
        assert "could not finalize" in content.lower()  # controlled fallback
        assert "<PERSON" not in content                 # never expose a token as content


@pytest.mark.asyncio
class TestF5_LlmUnavailable:
    @pytest.mark.parametrize("mode", [Mode.SHADOW, Mode.ACTIVE])
    async def test_llm_timeout_controlled_error_no_garbled_passthrough(self, analyzer, mode):
        res = await run(make(analyzer, TimeoutProvider()), mode)
        assert res.http_status == 502
        assert res.body["error"] == "upstream_unavailable"
        assert res.llm_derived_delivered is False


@pytest.mark.asyncio
class TestF6_GuardStageCrashes:
    async def test_inbound_guard_crash_active_blocks_no_llm(self, analyzer):
        p = FakeProvider()
        res = await run(make(analyzer, p, chaos_points=["guard_stage"]), Mode.ACTIVE)
        assert res.http_status == 503
        assert res.llm_called is False                  # blocked before LLM
        assert res.llm_derived_delivered is False

    async def test_inbound_guard_crash_shadow_continues(self, analyzer):
        p = FakeProvider()
        res = await run(make(analyzer, p, chaos_points=["guard_stage"]), Mode.SHADOW)
        assert res.llm_derived_delivered is True         # shadow skips observer, serves raw
        assert_no_pii_reached_llm(p)

    async def test_outbound_guard_crash_active_blocks(self, analyzer):
        p = FakeProvider()
        res = await run(make(analyzer, p, chaos_points=["guard_stage_out"]), Mode.ACTIVE)
        assert res.http_status == 503
        assert res.llm_derived_delivered is False         # raw answer withheld
        assert res.llm_called is True                     # LLM was called, answer not delivered


@pytest.mark.asyncio
class TestF1_AuditWriteFails:
    async def test_audit_failure_active_fails_closed(self, analyzer):
        res = await run(make(analyzer, chaos_points=["audit_write"]), Mode.ACTIVE)
        assert res.http_status == 503
        assert res.llm_derived_delivered is False         # un-audited decision withheld

    async def test_audit_failure_shadow_serves_raw(self, analyzer):
        res = await run(make(analyzer, chaos_points=["audit_write"]), Mode.SHADOW)
        assert res.llm_derived_delivered is True           # shadow: observe-only, traffic up
        assert res.failure == "audit_unavailable"


@pytest.mark.asyncio
async def test_active_never_delivers_llm_content_under_any_failure(analyzer):
    # Sweep: in ACTIVE, every injectable failure must withhold the model's answer.
    for point in ["pii_analyzer", "vault_write", "guard_stage", "guard_stage_out",
                  "llm_call", "audit_write"]:
        p = FakeProvider()
        res = await run(make(analyzer, p, chaos_points=[point]), Mode.ACTIVE)
        assert res.llm_derived_delivered is False, f"ACTIVE delivered LLM content under {point}"
