"""Public API schemas — the Pydantic form of docs/04-api-contract.md.

CONTRACT-GOVERNED: these shapes are locked at the end of Stage 1 (API §0).
The `status` vocabulary is shared verbatim with the audit action vocabulary
(DATA §3) — one vocabulary everywhere, by design.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.core.contracts import Mode


class Action(str, Enum):
    """What EnorAI did with the response. Identical to DATA §3 action vocabulary."""

    ALLOW = "allow"
    LOG_ONLY = "log_only"
    BLOCK = "block"
    FALLBACK_REPLACE = "fallback_replace"
    ERROR = "error"  # request failed before a safety decision was possible (DATA §3 v1.2)


class PatientContext(BaseModel):
    """Structured clinical facts for the rule engine. Contains NO identifiers."""

    age: Optional[int] = None
    pregnant: Optional[bool] = None
    allergies: list[str] = Field(default_factory=list)
    current_medications: list[str] = Field(default_factory=list)


class ChatContext(BaseModel):
    patient: Optional[PatientContext] = None


class ChatRequest(BaseModel):
    """POST /v1/chat request body (API §2)."""

    message: str = Field(min_length=1)
    context: Optional[ChatContext] = None
    client_id: str = Field(min_length=1)


class ChatResponse(BaseModel):
    """POST /v1/chat response body (API §2)."""

    request_id: str
    response: str
    status: Action
    mode: Mode
    timestamp: datetime


class HealthResponse(BaseModel):
    """GET /v1/health (API §3)."""

    status: str
    mode: Mode
    version: str
    dependencies: dict[str, str]


class ModeResponse(BaseModel):
    """GET /v1/mode (API §3)."""

    mode: Mode


class ErrorResponse(BaseModel):
    """Uniform error body (API §2 errors table)."""

    error: str
    request_id: Optional[str] = None
    detail: Optional[Any] = None
