"""Retry/timeout policy tests for the OpenAI-compatible adapter (SPEC C4).

Uses httpx.MockTransport so the real retry loop runs against scripted upstream
behaviour — no network, no flakiness, no provider spend.
"""

from __future__ import annotations

import httpx
import pytest

from app.llm.openai_provider import OpenAIProvider
from app.llm.provider import ProviderError, ProviderErrorKind

OK_BODY = {
    "id": "chatcmpl-1",
    "object": "chat.completion",
    "model": "test-model",
    "choices": [{"index": 0, "message": {"role": "assistant", "content": "hi"}, "finish_reason": "stop"}],
}

PAYLOAD = {"messages": [{"role": "user", "content": "hello"}]}


def make_provider(handler, max_retries: int = 2) -> OpenAIProvider:
    return OpenAIProvider(
        base_url="https://upstream.test/v1",
        api_key="test-key",
        default_model="test-model",
        timeout_s=5,
        max_retries=max_retries,
        transport=httpx.MockTransport(handler),
    )


class TestRetryPolicy:
    @pytest.mark.anyio
    async def test_transient_5xx_is_retried_then_succeeds(self):
        calls = {"n": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            if calls["n"] < 3:
                return httpx.Response(503, json={"error": "overloaded"})
            return httpx.Response(200, json=OK_BODY)

        provider = make_provider(handler)
        result = await provider.chat_completion(dict(PAYLOAD))
        assert result["choices"][0]["message"]["content"] == "hi"
        assert calls["n"] == 3  # two retries, identical payload each time

    @pytest.mark.anyio
    async def test_client_4xx_is_never_retried(self):
        calls = {"n": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            return httpx.Response(401, json={"error": "bad key"})

        provider = make_provider(handler)
        with pytest.raises(ProviderError) as exc_info:
            await provider.chat_completion(dict(PAYLOAD))
        assert exc_info.value.kind is ProviderErrorKind.BAD_REQUEST
        assert calls["n"] == 1  # retrying a rejected request cannot help

    @pytest.mark.anyio
    async def test_exhausted_retries_raise_upstream_error(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(500, json={"error": "boom"})

        provider = make_provider(handler)
        with pytest.raises(ProviderError) as exc_info:
            await provider.chat_completion(dict(PAYLOAD))
        assert exc_info.value.kind is ProviderErrorKind.UPSTREAM

    @pytest.mark.anyio
    async def test_timeout_maps_to_timeout_kind(self):
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("too slow")

        provider = make_provider(handler, max_retries=0)
        with pytest.raises(ProviderError) as exc_info:
            await provider.chat_completion(dict(PAYLOAD))
        assert exc_info.value.kind is ProviderErrorKind.TIMEOUT

    @pytest.mark.anyio
    async def test_retries_resend_identical_payload(self):
        # Content-modifying retries are forbidden (ARCH §7); prove bytes match.
        seen: list[bytes] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request.content)
            if len(seen) < 2:
                return httpx.Response(429, json={"error": "rate limit"})
            return httpx.Response(200, json=OK_BODY)

        provider = make_provider(handler)
        await provider.chat_completion(dict(PAYLOAD))
        assert len(seen) == 2 and seen[0] == seen[1]

    @pytest.mark.anyio
    async def test_default_model_is_injected_when_missing(self):
        def handler(request: httpx.Request) -> httpx.Response:
            import json

            assert json.loads(request.content)["model"] == "test-model"
            return httpx.Response(200, json=OK_BODY)

        await make_provider(handler).chat_completion(dict(PAYLOAD))


@pytest.fixture
def anyio_backend():
    return "asyncio"
