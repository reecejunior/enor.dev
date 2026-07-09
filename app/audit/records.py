"""Per-request audit record — the walking-skeleton slice of DATA §3.

Privacy discipline applies from the first row (DATA §1/§7): the skeleton has
no tokenization yet, so we store SHA-256 hashes of prompt and response, never
their raw text. Scrubbed text lands in the record once Component 2 exists.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.core.contracts import Mode


def sha256_of(payload: Any) -> str:
    """Canonical hash of any JSON-able payload (sorted keys → stable)."""
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


class RequestAuditRecord(BaseModel):
    """One row in `audit_requests` — one per request through the gateway, errors included."""

    request_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    client_id: str = "unknown"
    mode: Mode
    endpoint: str
    prompt_sha256: Optional[str] = None      # hash of the inbound messages — never raw text
    response_sha256: Optional[str] = None    # hash of the outbound body — never raw text
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    status_code: int
    action: str                              # allow | log_only | block | fallback_replace | error
    error: Optional[str] = None              # error kind/summary — never secrets, never raw text
    latency_ms: float
