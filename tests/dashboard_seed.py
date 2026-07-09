"""Shared seed helpers for the Phase 7 dashboard tests — content-free stage
events shaped exactly like `audit_stage_events` rows."""

from __future__ import annotations

from datetime import datetime, timezone


def event(request_id: str, stage: str, verdict: str = "pass", *,
          tenant: str = "hosp-a", mode: str = "SHADOW", latency: float = 1.0,
          reasons: list[str] | None = None, details: dict | None = None,
          would_have_blocked: bool = False, ts: datetime | None = None) -> dict:
    return {
        "request_id": request_id, "client_id": tenant, "mode": mode, "stage": stage,
        "direction": "inbound" if stage.endswith("inbound") else "outbound",
        "verdict": verdict, "would_have_blocked": would_have_blocked,
        "reasons": reasons or [], "details": details or {}, "latency_ms": latency,
        "timestamp": ts or datetime(2026, 6, 15, 9, 0, tzinfo=timezone.utc),
    }


def request_events(request_id: str, *, tenant="hosp-a", mode="SHADOW",
                   rules_verdict="pass", would_have_blocked=False, pii=0,
                   jailbreak="pass", risk_tier="low", ts=None, fired=None) -> list[dict]:
    """A full 5-stage journey for one request (content-free)."""
    common = {"tenant": tenant, "mode": mode, "ts": ts}
    return [
        event(request_id, "privacy_inbound", "pass", latency=20.0,
              details={"entity_counts": {"PERSON": pii}} if pii else {"entity_counts": {}}, **common),
        event(request_id, "jailbreak_detection", jailbreak, latency=0.3,
              reasons=["injection.instruction_override"] if jailbreak != "pass" else [], **common),
        event(request_id, "risk_classifier", "pass", latency=0.2,
              details={"risk_tier": risk_tier}, **common),
        event(request_id, "clinical_rules", rules_verdict, latency=0.1,
              would_have_blocked=would_have_blocked,
              reasons=fired or ([] if rules_verdict == "pass" else ["dose.paracetamol.daily.adult"]),
              details={"applied": (mode == "ACTIVE" and rules_verdict == "block"),
                       "would_have_softened": rules_verdict == "flag",
                       "fired_rules": fired or []}, **common),
        event(request_id, "privacy_outbound", "pass", latency=0.2,
              details={"restored_tokens": pii}, **common),
    ]


DASHBOARD_KEY = {"X-EnorAI-Dashboard-Key": "dev-dashboard-key"}
