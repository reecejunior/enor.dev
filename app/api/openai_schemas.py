"""OpenAI chat-completions wire format — EnorAI's public proxy surface (ADR-007).

Drop-in fidelity is the point: we validate only what we must (messages exist,
streaming not yet supported) and forward everything else untouched, including
fields we don't know about (`extra="allow"` keeps them through model_dump()).
Any OpenAI-compatible client pointed at EnorAI's base URL must just work.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="allow")

    role: str
    content: Any = None  # OpenAI allows string or content-part arrays; we pass through


class ChatCompletionRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    model: Optional[str] = None  # defaulted from settings when omitted
    messages: list[ChatMessage] = Field(min_length=1)
    stream: bool = False  # streaming is rejected with 400 until it is truly supported

    def upstream_payload(self, default_model: str) -> dict[str, Any]:
        """The exact JSON forwarded to the provider (unknown fields preserved)."""
        payload = self.model_dump(exclude_unset=True)
        payload.setdefault("model", self.model or default_model)
        payload.pop("stream", None)  # never forward a stream request we can't honour
        return payload
