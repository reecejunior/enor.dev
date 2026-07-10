"""Audit repository — Component 7's storage seam.

The gateway depends on the abstract repository only; Postgres is the real
implementation (ADR-006), the in-memory one exists for unit tests (per
ADR-006: tests mock the repository rather than substitute SQLite semantics).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from sqlalchemy.sql import text

from app.audit.models import AuditRequestRow, AuditStageEventRow, Base
from app.audit.records import RequestAuditRecord


# Content-free decision keys the stages emit that are safe to persist into the
# `details` JSON column. This is an EXPLICIT ALLOW-LIST (never copy the whole
# payload) so no raw prompt/response/PII value can ever reach the audit store —
# every key here holds only counts, ids, tiers, or booleans. Consumed by the
# Phase 7 dashboard (docs/phase7_audit_fields_used.md).
_SAFE_DETAIL_KEYS = (
    "entity_counts",       # privacy_inbound: {entity_type: count}
    "category_counts",     # jailbreak / risk: {category: count}
    "risk_tier",           # risk_classifier: low|medium|high
    "risk_tier_in",        # clinical_rules: tier seen on input
    "score",               # jailbreak risk score (number)
    "fired_rules",         # rule ids (list of strings)
    "would_have_softened", # clinical_rules bool
    "applied",             # clinical_rules bool
    "restored_tokens",     # privacy_outbound: count only
)


def stage_event_row_from_payload(payload: dict) -> AuditStageEventRow:
    """Map a stage audit payload (see app/pipeline/stages) onto the DATA §3a
    `audit_stage_events` row.

    `details` is filled from an explicit content-free allow-list (`_SAFE_DETAIL_KEYS`)
    — counts, ids, tiers, booleans only — so value leakage is impossible by
    construction. `would_have_blocked` is honoured from the payload (the
    enforcement point sets it; other stages default False).
    """
    stage_name: str = payload["stage_name"]
    details = {k: payload[k] for k in _SAFE_DETAIL_KEYS if k in payload}
    return AuditStageEventRow(
        event_id=str(uuid4()),
        request_id=payload["request_id"],
        client_id=payload.get("tenant_id", "unknown"),
        mode=str(payload.get("mode", "shadow")).upper(),
        stage=stage_name,
        direction="inbound" if stage_name.endswith("inbound") else "outbound",
        verdict=payload["verdict"],
        would_have_blocked=bool(payload.get("would_have_blocked", False)),
        reasons=payload.get("reasons", []),
        details=details,
        latency_ms=payload["latency_ms"],
        timestamp=datetime.now(timezone.utc),
    )


class AuditRepository(ABC):
    @abstractmethod
    async def insert_request(self, record: RequestAuditRecord) -> None:
        """Persist one per-request audit row. Must raise on failure — the
        gateway decides what a failed audit write means under the current mode."""

    @abstractmethod
    async def insert_stage_event(self, payload: dict) -> None:
        """Persist one per-stage audit event (DATA §3a)."""

    @abstractmethod
    async def ping(self) -> bool:
        """Health-check the store."""


class PostgresAuditRepository(AuditRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def create_tables(self) -> None:
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def insert_request(self, record: RequestAuditRecord) -> None:
        async with self._sessions() as session:
            session.add(AuditRequestRow(**record.model_dump()))
            await session.commit()

    async def insert_stage_event(self, payload: dict) -> None:
        async with self._sessions() as session:
            session.add(stage_event_row_from_payload(payload))
            await session.commit()

    async def ping(self) -> bool:
        try:
            async with self._engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False


class InMemoryAuditRepository(AuditRepository):
    """Test double. Never used outside tests."""

    def __init__(self) -> None:
        self.requests: list[RequestAuditRecord] = []
        self.stage_events: list[dict] = []
        self.fail_inserts = False  # flip to simulate audit-store failure

    async def insert_request(self, record: RequestAuditRecord) -> None:
        if self.fail_inserts:
            raise RuntimeError("simulated audit store failure")
        self.requests.append(record)

    async def insert_stage_event(self, payload: dict) -> None:
        if self.fail_inserts:
            raise RuntimeError("simulated audit store failure")
        self.stage_events.append(payload)

    async def ping(self) -> bool:
        return not self.fail_inserts
