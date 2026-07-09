"""Per-tenant SHADOW/ACTIVE configuration + audited mode changes (Phase 6).

Resolution is DEFAULT-SAFE (constraint 2): a tenant with no explicit config, or
ANY resolution error/ambiguity, resolves to SHADOW — never ACTIVE by accident.
A fresh deployment is SHADOW everywhere.

Flipping a tenant to ACTIVE is a deliberate, audited action (constraint 5): it
requires a non-empty actor and an explicit acknowledgement, and writes a
`mode_change` row (tenant, old, new, actor, timestamp) to the audit store.

The resolved mode is read once per request into `ctx.mode`; per the parity
invariant, downstream stages receive it but must not branch on it — only the
enforcement point (`app/rules/enforcement.py`) may.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone

from sqlalchemy import DateTime, String, select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from sqlalchemy.orm import Mapped, mapped_column

from app.audit.models import Base
from app.pipeline.contracts import Mode

DEFAULT_MODE = Mode.SHADOW


class TenantConfigRow(Base):
    """Current mode for a tenant. Absence of a row => DEFAULT_MODE (SHADOW)."""

    __tablename__ = "tenant_config"

    tenant_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    mode: Mapped[str] = mapped_column(String(10))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_by: Mapped[str] = mapped_column(String(120))


class ModeChangeRow(Base):
    """Immutable audit of every mode change (who flipped what, when)."""

    __tablename__ = "mode_change_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    tenant_id: Mapped[str] = mapped_column(String(120), index=True)
    old_mode: Mapped[str] = mapped_column(String(10))
    new_mode: Mapped[str] = mapped_column(String(10))
    actor: Mapped[str] = mapped_column(String(120))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


def _coerce_mode(raw: str | None) -> Mode:
    """Parse a stored mode string; ANY unrecognized/None value -> DEFAULT (SHADOW)."""
    try:
        return Mode(str(raw).strip().lower())
    except (ValueError, AttributeError):
        return DEFAULT_MODE


class ModeStore(ABC):
    """Tenant->mode resolution + audited changes."""

    @abstractmethod
    async def resolve(self, tenant_id: str) -> Mode:
        """Return the tenant's mode. Default-safe: unknown/error -> SHADOW."""

    @abstractmethod
    async def set_mode(self, tenant_id: str, mode: Mode, actor: str,
                       acknowledge_active: bool = False) -> None:
        """Set a tenant's mode (audited). Flipping to ACTIVE requires a non-empty
        actor AND acknowledge_active=True — it cannot be flipped casually."""


class PostgresModeStore(ModeStore):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def create_tables(self) -> None:
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def resolve(self, tenant_id: str) -> Mode:
        try:
            async with self._sessions() as session:
                row = await session.get(TenantConfigRow, tenant_id)
                return _coerce_mode(row.mode) if row is not None else DEFAULT_MODE
        except Exception:
            # Any DB/resolution error resolves SHADOW — never ACTIVE by accident.
            return DEFAULT_MODE

    async def set_mode(self, tenant_id: str, mode: Mode, actor: str,
                       acknowledge_active: bool = False) -> None:
        if not actor.strip():
            raise ValueError("mode change requires a non-empty actor")
        if mode is Mode.ACTIVE and not acknowledge_active:
            raise ValueError(
                "flipping a tenant to ACTIVE requires acknowledge_active=True "
                "(deliberate, audited action)"
            )
        now = datetime.now(timezone.utc)
        async with self._sessions() as session:
            row = await session.get(TenantConfigRow, tenant_id)
            old = _coerce_mode(row.mode) if row is not None else DEFAULT_MODE
            if row is None:
                session.add(TenantConfigRow(tenant_id=tenant_id, mode=mode.value,
                                            updated_at=now, updated_by=actor))
            else:
                row.mode = mode.value
                row.updated_at = now
                row.updated_by = actor
            session.add(ModeChangeRow(tenant_id=tenant_id, old_mode=old.value,
                                      new_mode=mode.value, actor=actor, timestamp=now))
            await session.commit()


class InMemoryModeStore(ModeStore):
    """Test double with identical semantics (default-safe, audited changes)."""

    def __init__(self) -> None:
        self._modes: dict[str, Mode] = {}
        self.changes: list[dict] = []
        self.fail_resolve = False  # flip to simulate a resolution error

    async def resolve(self, tenant_id: str) -> Mode:
        if self.fail_resolve:
            return DEFAULT_MODE  # error -> SHADOW
        return self._modes.get(tenant_id, DEFAULT_MODE)

    async def set_mode(self, tenant_id: str, mode: Mode, actor: str,
                       acknowledge_active: bool = False) -> None:
        if not actor.strip():
            raise ValueError("mode change requires a non-empty actor")
        if mode is Mode.ACTIVE and not acknowledge_active:
            raise ValueError("flipping to ACTIVE requires acknowledge_active=True")
        old = self._modes.get(tenant_id, DEFAULT_MODE)
        self._modes[tenant_id] = mode
        self.changes.append({"tenant_id": tenant_id, "old_mode": old.value,
                             "new_mode": mode.value, "actor": actor,
                             "timestamp": datetime.now(timezone.utc).isoformat()})
