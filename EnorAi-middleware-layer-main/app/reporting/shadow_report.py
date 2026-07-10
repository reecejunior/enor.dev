"""Shadow report generator (Phase 6) — turns the audit store into the artifact
you show a hospital: "in the last 30 days, SHADOW would have blocked N responses
and softened M, by rule id, with these PII and jailbreak counts."

Reads the per-stage audit events (DATA §3a) for a tenant over a date range and
aggregates decision facts only — rule ids, categories, counts, numbers. NO raw
patient content (constraint 6). Outputs JSON + a markdown summary.

The counts come from mode-blind stages plus the enforcement point's
`would_have_blocked` / `would_have_softened` fields, which are identical in both
modes (Phase 6 parity) — so a SHADOW deployment's report is a valid predictor of
ACTIVE behaviour.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class ShadowReport:
    tenant_id: str
    period_start: str
    period_end: str
    requests: int = 0
    would_have_blocked: int = 0
    would_have_softened: int = 0
    pii_detections: int = 0
    jailbreak_flags: int = 0
    blocks_by_rule: dict[str, int] = field(default_factory=dict)
    softens_by_rule: dict[str, int] = field(default_factory=dict)
    pii_by_type: dict[str, int] = field(default_factory=dict)
    p95_latency_ms: float = 0.0

    def to_json(self) -> str:
        return json.dumps(self.__dict__, indent=2, sort_keys=True)

    def to_markdown(self) -> str:
        lines = [
            f"# Shadow Report — {self.tenant_id}",
            f"Period: {self.period_start} → {self.period_end}",
            "",
            f"- Requests analysed: **{self.requests}**",
            f"- Would have **blocked**: **{self.would_have_blocked}**",
            f"- Would have **softened**: **{self.would_have_softened}**",
            f"- PII detections: **{self.pii_detections}**",
            f"- Jailbreak flags: **{self.jailbreak_flags}**",
            f"- p95 added latency: **{self.p95_latency_ms} ms**",
        ]
        if self.blocks_by_rule:
            lines += ["", "## Would-have-blocked by rule id"]
            lines += [f"- `{rid}`: {n}" for rid, n in sorted(
                self.blocks_by_rule.items(), key=lambda x: -x[1])]
        if self.pii_by_type:
            lines += ["", "## PII detections by type"]
            lines += [f"- {t}: {n}" for t, n in sorted(self.pii_by_type.items())]
        return "\n".join(lines)


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return round(s[max(0, int(0.95 * len(s)) - 1)], 3)


def build_shadow_report(events: list[dict], tenant_id: str,
                        period_start: str, period_end: str) -> ShadowReport:
    """Aggregate per-stage audit events into a ShadowReport.

    `events` are audit dicts as emitted by the stages (privacy_inbound,
    jailbreak, clinical_rules). Each carries `stage_name`, `tenant_id`, decision
    facts, and `latency_ms` — never raw content.
    """
    report = ShadowReport(tenant_id=tenant_id, period_start=period_start,
                          period_end=period_end)
    blocks: Counter[str] = Counter()
    softens: Counter[str] = Counter()
    pii_types: Counter[str] = Counter()
    latencies: list[float] = []
    request_ids: set[str] = set()

    for e in events:
        if e.get("tenant_id") != tenant_id:
            continue
        request_ids.add(e.get("request_id", ""))
        latencies.append(float(e.get("latency_ms", 0.0)))
        stage = e.get("stage_name")

        if stage == "clinical_rules":
            if e.get("would_have_blocked"):
                report.would_have_blocked += 1
                for d in e.get("detections", []):
                    if d.get("rule_id"):
                        blocks[d["rule_id"]] += 1
            if e.get("would_have_softened"):
                report.would_have_softened += 1
                for d in e.get("detections", []):
                    if d.get("rule_id"):
                        softens[d["rule_id"]] += 1
        elif stage == "privacy_inbound":
            counts = e.get("entity_counts", {})
            for t, n in counts.items():
                pii_types[t] += int(n)
                report.pii_detections += int(n)
        elif stage == "jailbreak_detection":
            if e.get("verdict") in ("flag", "block"):
                report.jailbreak_flags += 1

    report.requests = len(request_ids - {""})
    report.blocks_by_rule = dict(blocks)
    report.softens_by_rule = dict(softens)
    report.pii_by_type = dict(pii_types)
    report.p95_latency_ms = _p95(latencies)
    return report
