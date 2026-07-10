"""Schemas for the internal Engine API (Phase 9 integration).

These stateless endpoints expose the real EnorAI engines (Presidio-backed PHI
detection + tokenization; risk classifier + deterministic clinical rules) to the
public API gateway (enorAi_dev_backend). They are content-free at the storage
boundary — the token map is returned inline for the caller to persist; the
middleware stores nothing here.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class EngineTokenizeRequest(BaseModel):
    input_text: str = Field(min_length=1)


class EngineTokenizeResponse(BaseModel):
    scrubbed_text: str
    entities_found: int
    token_map: dict[str, str]   # token -> original value (caller persists this)
    processing_time_ms: float
    engine: str = "presidio+zw-recognizers"


class EngineValidateRequest(BaseModel):
    llm_output: str = Field(min_length=1)
    clinical_threshold: float = Field(default=0.8, ge=0.0, le=1.0)


class EngineValidateResponse(BaseModel):
    status: str            # passed | flagged
    confidence_score: float
    action: str            # none | route_to_human
    reason: str
    verdict: str           # underlying rules verdict (pass/flag/block)
    risk_tier: str         # underlying risk tier (low/medium/high)
    fired_rules: list[str] = Field(default_factory=list)
    engine: str = "risk-classifier+clinical-rules"


class ChatRequest(BaseModel):
    """The therapeutic chatbot's contract: a single user message."""

    message: str = Field(min_length=1)


class ChatResponse(BaseModel):
    """The chatbot's expected shape (response + trust_score), plus transparency
    fields. trust_score < 0.4 is treated as high-risk by the chatbot."""

    response: str
    trust_score: float
    verdict: str = "pass"
    risk_tier: str = "low"
    fired_rules: list[str] = Field(default_factory=list)
