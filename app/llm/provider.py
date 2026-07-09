"""LLM provider adapter interface (Component 4).

The rest of EnorAI is provider-agnostic: it speaks to this interface only.
Adding a second provider means adding one adapter module, not touching the
pipeline (SPEC C4). One concrete adapter exists for Phase 1 (openai_compatible);
a second is added only after the walking skeleton is boringly reliable.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, ClassVar, Optional


class ProviderErrorKind(str, Enum):
    TIMEOUT = "timeout"          # upstream did not answer in time
    UPSTREAM = "upstream_error"  # transport failure or 5xx/429 after retries
    BAD_REQUEST = "bad_request"  # upstream rejected the request (4xx) — never retried


class ProviderError(Exception):
    """Uniform provider failure. The gateway maps kinds to API error responses."""

    def __init__(self, kind: ProviderErrorKind, detail: str, status_code: Optional[int] = None):
        super().__init__(detail)
        self.kind = kind
        self.detail = detail
        self.status_code = status_code


class LLMProvider(ABC):
    """Contract for all provider adapters.

    `chat_completion` takes and returns OpenAI chat-completions wire-format
    dicts — pass-through fidelity is a feature (ADR-007). Adapters own their
    HTTP client, timeouts, and retry policy; callers never retry (retrying at
    two layers multiplies requests).
    """

    name: ClassVar[str]

    @abstractmethod
    async def chat_completion(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Forward one chat-completion request; return the provider's JSON body.

        Raises ProviderError on any failure. Implementations MUST NOT mutate
        message content — identical-payload retries are safe, content-modifying
        retries are forbidden (ARCH §7).
        """

    async def aclose(self) -> None:  # optional cleanup hook
        return None
