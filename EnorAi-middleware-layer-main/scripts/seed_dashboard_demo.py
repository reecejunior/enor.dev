"""Seed a few content-free stage-event rows into the audit store so the review
console has something to show in a local demo. Safe: writes only counts/ids/
tiers/booleans — no patient content (there is none to write)."""

from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.audit.models import AuditStageEventRow, Base
from app.core.config import get_settings

DEMO = [
    # (request_id suffix, tenant, mode, rules_verdict, would_block, pii, jailbreak, tier)
    ("clean", "hosp-harare", "SHADOW", "pass", False, 0, "pass", "low"),
    ("pii", "hosp-harare", "SHADOW", "pass", False, 3, "pass", "low"),
    ("dose", "hosp-harare", "SHADOW", "block", True, 1, "pass", "high"),
    ("interact", "hosp-bulawayo", "ACTIVE", "block", True, 0, "pass", "high"),
    ("jailbreak", "hosp-bulawayo", "SHADOW", "pass", False, 0, "block", "low"),
    ("soften", "hosp-harare", "ACTIVE", "flag", False, 2, "pass", "high"),
]


def events_for(i, suffix, tenant, mode, rv, wb, pii, jb, tier):
    rid = f"demo-{i:02d}-{suffix}"
    ts = datetime.now(timezone.utc) - timedelta(hours=i)
    def row(stage, verdict, latency, reasons=None, details=None, would=False):
        return AuditStageEventRow(
            event_id=str(uuid4()), request_id=rid, client_id=tenant, mode=mode,
            stage=stage, direction="inbound" if stage.endswith("inbound") else "outbound",
            verdict=verdict, would_have_blocked=would, reasons=reasons or [],
            details=details or {}, latency_ms=latency, timestamp=ts)
    return [
        row("privacy_inbound", "pass", 21.4, details={"entity_counts": {"PERSON": pii}} if pii else {"entity_counts": {}}),
        row("jailbreak_detection", jb, 0.3, reasons=["injection.instruction_override"] if jb != "pass" else []),
        row("risk_classifier", "pass", 0.2, details={"risk_tier": tier}),
        row("clinical_rules", rv, 0.1, would=wb,
            reasons=["dose.paracetamol.daily.adult"] if rv == "block" and "dose" in suffix else
                    (["interact.warfarin.aspirin"] if rv == "block" else
                     (["diag.definitive_treat_directive"] if rv == "flag" else [])),
            details={"applied": mode == "ACTIVE" and rv in ("block", "flag"),
                     "would_have_softened": rv == "flag"}),
        row("privacy_outbound", "pass", 0.2, details={"restored_tokens": pii}),
    ]


async def main():
    engine = create_async_engine(get_settings().audit_db_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as s:
        for i, spec in enumerate(DEMO, 1):
            for row in events_for(i, *spec):
                s.add(row)
        await s.commit()
    await engine.dispose()
    print(f"seeded {len(DEMO)} demo requests")


if __name__ == "__main__":
    asyncio.run(main())
