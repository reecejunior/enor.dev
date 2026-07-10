"""OpenAI-compatible provider adapter — the one concrete adapter for Phase 1.

Works against api.openai.com or ANY OpenAI-compatible base URL (Azure-style
gateways, OpenRouter, Groq, a local llama.cpp/Ollama server) via LLM_BASE_URL —
which also lets the demo run against a local stub with zero code change.

Retry policy (SPEC C4):
- Retries: timeouts, transport errors, HTTP 429 and 5xx — transient by nature.
- Never retried: other 4xx — the request itself is wrong; retrying can't fix it.
- Retries always resend the IDENTICAL payload. Modifying content on retry
  (e.g. de-tokenized text) is forbidden (ARCH §7).
- Backoff: 0.5s, 1.0s (max 2 retries → at most 3 attempts).
"""

from __future__ import annotations

import asyncio
from typing import Any, Optional

import httpx

from app.llm.provider import LLMProvider, ProviderError, ProviderErrorKind


class OpenAIProvider(LLMProvider):
    name = "openai_compatible"

    def __init__(
        self,
        base_url: str,
        api_key: str,
        default_model: str,
        timeout_s: float = 30.0,
        max_retries: int = 2,
        transport: Optional[httpx.AsyncBaseTransport] = None,  # injectable for tests
    ) -> None:
        self._default_model = default_model
        self._max_retries = max_retries
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers=headers,
            timeout=timeout_s,
            transport=transport,
        )

    async def chat_completion(self, payload: dict[str, Any]) -> dict[str, Any]:
        payload.setdefault("model", self._default_model)
        last_error = ProviderError(ProviderErrorKind.UPSTREAM, "no attempt made")

        for attempt in range(self._max_retries + 1):
            try:
                response = await self._client.post("/chat/completions", json=payload)
            except httpx.TimeoutException as exc:
                last_error = ProviderError(ProviderErrorKind.TIMEOUT, f"provider timeout: {exc}")
            except httpx.TransportError as exc:
                last_error = ProviderError(ProviderErrorKind.UPSTREAM, f"transport failure: {exc}")
            else:
                if response.status_code == 200:
                    return response.json()
                if response.status_code == 429 or response.status_code >= 500:
                    last_error = ProviderError(
                        ProviderErrorKind.UPSTREAM,
                        f"upstream returned {response.status_code}",
                        status_code=response.status_code,
                    )
                else:
                    # Client error: our request is wrong; retrying cannot help.
                    raise ProviderError(
                        ProviderErrorKind.BAD_REQUEST,
                        f"upstream rejected request ({response.status_code}): {response.text[:500]}",
                        status_code=response.status_code,
                    )

            if attempt < self._max_retries:
                await asyncio.sleep(0.5 * (2**attempt))

        raise last_error

    async def aclose(self) -> None:
        await self._client.aclose()
