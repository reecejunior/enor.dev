"""Weekly shadow-log review pack (Phase 8, Step 5) — the actual product.

From the audit store's stage events, generate a tenant's week in review:
would-have-blocked / would-have-softened / PII / jailbreak counts by rule id and
category; **false-positive candidates** (the flagged/blocked requests an operator
should sanity-check); **dead rules** (ACTIVE rules that never fired) and **hot
rules** (fired most); and the p95 latency trend. Output JSON + a readable
markdown pack.

Pure over a list of stage-event dicts (as in `audit_stage_events`) so it is
unit-testable; a thin loader reads them from the store for the real run.
Content-free throughout — rule ids, categories, counts, request ids, numbers.
"""

from __future__ import annotations

import json
import statistics
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime


@dataclass
class WeeklyReviewPack:
    tenant_id: str
    period_from: str
    period_to: str
    requests: int = 0
    would_have_blocked: int = 0
    would_have_softened: int = 0
    pii_detections: int = 0
    jailbreak_flags: int = 0
    blocks_by_rule: dict[str, int] = field(default_factory=dict)
    softens_by_rule: dict[str, int] = field(default_factory=dict)
    hot_rules: list[tuple[str, int]] = field(default_factory=list)
    dead_rules: list[str] = field(default_factory=list)
    false_positive_candidates: dict[str, list[str]] = field(default_factory=dict)
    latency_p95_by_day: dict[str, float] = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True)

    def to_markdown(self) -> str:
        lines = [
            f"# Weekly Review — {self.tenant_id}",
            f"Period: {self.period_from} to {self.period_to}",
            "",
            "## Headline",
            f"- Requests analysed: **{self.requests}**",
            f"- Would have blocked: **{self.would_have_blocked}**",
            f"- Would have softened: **{self.would_have_softened}**",
            f"- PII detections: **{self.pii_detections}**",
            f"- Jailbreak flags: **{self.jailbreak_flags}**",
        ]
        if self.hot_rules:
            lines += ["", "## Hot rules (fired most — review for false positives)"]
            lines += [f"- `{rid}`: {n}" for rid, n in self.hot_rules]
        if self.dead_rules:
            lines += ["", "## Dead rules (ACTIVE but never fired this week)"]
            lines += [f"- `{rid}`" for rid in self.dead_rules]
        if self.false_positive_candidates:
            lines += ["", "## False-positive candidates (sanity-check these)"]
            for rid, req_ids in self.false_positive_candidates.items():
                sample = ", ".join(req_ids[:5])
                lines += [f"- `{rid}` — {len(req_ids)} request(s): {sample}"]
        if self.latency_p95_by_day:
            lines += ["", "## p95 added latency by day (ms)"]
            lines += [f"- {d}: {v}" for d, v in sorted(self.latency_p95_by_day.items())]
        return "\n".join(lines)


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return round(s[max(0, int(-(-len(s) * 95 // 100)) - 1)], 3)


def build_weekly_pack(
    events: list[dict], *, tenant_id: str, period_from: str, period_to: str,
    active_rule_ids: set[str],
) -> WeeklyReviewPack:
    """Aggregate one tenant's week of stage events into a review pack."""
    pack = WeeklyReviewPack(tenant_id=tenant_id, period_from=period_from, period_to=period_to)
    blocks: Counter[str] = Counter()
    softens: Counter[str] = Counter()
    fired: Counter[str] = Counter()
    fp_candidates: dict[str, list[str]] = defaultdict(list)
    per_request_latency: dict[str, float] = defaultdict(float)
    request_day: dict[str, str] = {}
    request_ids: set[str] = set()

    tenant_events = [e for e in events if e.get("client_id") == tenant_id]
    for e in tenant_events:
        rid = e.get("request_id", "")
        request_ids.add(rid)
        per_request_latency[rid] += float(e.get("latency_ms") or 0.0)
        ts = e.get("timestamp")
        if isinstance(ts, datetime):
            request_day[rid] = ts.date().isoformat()

        stage = e.get("stage")
        if stage == "privacy_inbound":
            pack.pii_detections += sum(int(v) for v in
                                       (e.get("details") or {}).get("entity_counts", {}).values())
        elif stage == "jailbreak_detection" and e.get("verdict") in ("flag", "block"):
            pack.jailbreak_flags += 1
        elif stage == "clinical_rules":
            rule_ids = [r for r in (e.get("reasons") or []) if not r.startswith("category:")]
            for rid_ in rule_ids:
                fired[rid_] += 1
            if e.get("would_have_blocked"):
                pack.would_have_blocked += 1
                for rid_ in rule_ids:
                    blocks[rid_] += 1
                    fp_candidates[rid_].append(rid)  # request id to sanity-check
            if (e.get("details") or {}).get("would_have_softened"):
                pack.would_have_softened += 1
                for rid_ in rule_ids:
                    softens[rid_] += 1

    pack.requests = len(request_ids - {""})
    pack.blocks_by_rule = dict(blocks)
    pack.softens_by_rule = dict(softens)
    pack.hot_rules = sorted(fired.items(), key=lambda x: (-x[1], x[0]))[:10]
    pack.dead_rules = sorted(active_rule_ids - set(fired))
    pack.false_positive_candidates = {k: v for k, v in fp_candidates.items()}

    # p95 latency per day (over per-request totals)
    day_latencies: dict[str, list[float]] = defaultdict(list)
    for rid, total in per_request_latency.items():
        day = request_day.get(rid)
        if day:
            day_latencies[day].append(total)
    pack.latency_p95_by_day = {d: _p95(v) for d, v in day_latencies.items()}
    return pack


def active_rule_ids_from_book() -> set[str]:
    """The ACTIVE rule ids from the current rulebook (for dead-rule detection)."""
    from app.rules.validate_rulebook import load_rulebook

    return {r.id for r in load_rulebook().active()}
