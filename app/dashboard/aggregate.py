"""Pure aggregation helpers for the dashboard (Phase 7).

Turns a request's stage-event dicts (as stored in `audit_stage_events`) into the
request-level summary the UI shows. Pure and deterministic — no DB, no I/O — so
it is unit-tested directly. Consumes only content-free fields (verdict, counts,
tiers, ids, latency); it has no access to and never reconstructs raw content.
"""

from __future__ import annotations

from typing import Any, Iterable

# Pipeline execution order (stage names as emitted by the stages).
STAGE_ORDER = [
    "privacy_inbound",
    "jailbreak_detection",
    "risk_classifier",
    "clinical_rules",
    "privacy_outbound",
]
_VERDICT_RANK = {"pass": 0, "flag": 1, "block": 2}


def _stage_index(name: str) -> int:
    return STAGE_ORDER.index(name) if name in STAGE_ORDER else len(STAGE_ORDER)


def order_stages(events: Iterable[dict]) -> list[dict]:
    """Return the stage events in pipeline execution order."""
    return sorted(events, key=lambda e: (_stage_index(e.get("stage", "")),
                                         e.get("timestamp") or ""))


def terminal_verdict(events: list[dict]) -> str:
    """The terminal enforcement verdict for the request.

    Prefer the clinical_rules stage's verdict (the output gate); otherwise the
    highest-severity verdict seen across stages (BLOCK > FLAG > PASS).
    """
    rules = next((e for e in events if e.get("stage") == "clinical_rules"), None)
    if rules is not None:
        return rules.get("verdict", "pass")
    worst = "pass"
    for e in events:
        v = e.get("verdict", "pass")
        if _VERDICT_RANK.get(v, 0) > _VERDICT_RANK.get(worst, 0):
            worst = v
    return worst


def pii_count(events: list[dict]) -> int:
    """Total PII entities detected inbound (sum of entity_counts)."""
    inbound = next((e for e in events if e.get("stage") == "privacy_inbound"), None)
    if inbound is None:
        return 0
    counts = (inbound.get("details") or {}).get("entity_counts", {})
    return sum(int(v) for v in counts.values())


def jailbreak_flagged(events: list[dict]) -> bool:
    jb = next((e for e in events if e.get("stage") == "jailbreak_detection"), None)
    return jb is not None and jb.get("verdict") in ("flag", "block")


def risk_tier(events: list[dict]) -> str | None:
    risk = next((e for e in events if e.get("stage") == "risk_classifier"), None)
    if risk is None:
        return None
    return (risk.get("details") or {}).get("risk_tier")


def would_have_blocked(events: list[dict]) -> bool:
    return any(bool(e.get("would_have_blocked")) for e in events)


def applied(events: list[dict]) -> bool:
    rules = next((e for e in events if e.get("stage") == "clinical_rules"), None)
    return bool((rules.get("details") or {}).get("applied")) if rules else False


def total_latency_ms(events: list[dict]) -> float:
    return round(sum(float(e.get("latency_ms") or 0.0) for e in events), 3)


def request_timestamp(events: list[dict]) -> Any:
    times = [e.get("timestamp") for e in events if e.get("timestamp") is not None]
    return min(times) if times else None


def summarize_request(request_id: str, events: list[dict]) -> dict:
    """Build the request-list summary row from a request's stage events."""
    ev = list(events)
    tenant = ev[0].get("client_id", "unknown") if ev else "unknown"
    mode = (ev[0].get("mode", "shadow") if ev else "shadow")
    return {
        "request_id": request_id,
        "timestamp": request_timestamp(ev),
        "tenant_id": tenant,
        "mode": str(mode).lower(),
        "verdict": terminal_verdict(ev),
        "risk_tier": risk_tier(ev),
        "pii_count": pii_count(ev),
        "jailbreak_flagged": jailbreak_flagged(ev),
        "would_have_blocked": would_have_blocked(ev),
        "total_latency_ms": total_latency_ms(ev),
    }


def percentile(sorted_values: list[float], pct: float) -> float:
    """Nearest-rank percentile (pct in 0..100). Empty -> 0.0."""
    if not sorted_values:
        return 0.0
    rank = max(1, -(-len(sorted_values) * pct // 100))  # ceil(n*pct/100), >=1
    return round(sorted_values[int(rank) - 1], 3)
