"""Token vault — the ONLY place raw PII may be written, encrypted at rest.

Table ``token_vault(request_id, tenant_id, token, entity_type,
value_encrypted, created_at, expires_at)`` with unique constraint
``(request_id, token)``. Values are Fernet-encrypted with the key from the
``VAULT_KEY`` environment variable; the application MUST refuse to start the
privacy engine without it — there is no default key, ever.

Purge policy: ``expires_at`` defaults to created_at + 24h; ``purge_expired()``
deletes expired rows. NOTE (production): schedule purge_expired() (cron /
APScheduler) — the MVP calls it opportunistically and documents the gap in
docs/phase2_report.md.

The vault never leaves hospital infrastructure: it lives in the same Postgres
as the audit store, which per ADR-001/OPS deploys inside the hospital boundary.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from cryptography.fernet import Fernet
from sqlalchemy import DateTime, LargeBinary, String, UniqueConstraint, delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from sqlalchemy.orm import Mapped, mapped_column

from app.audit.models import Base

RETENTION = timedelta(hours=24)


class TokenVaultRow(Base):
    """One token->value mapping for one request. `value_encrypted` is Fernet
    ciphertext — raw PII never touches this table unencrypted."""

    __tablename__ = "token_vault"
    __table_args__ = (UniqueConstraint("request_id", "token", name="uq_token_vault_request_token"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(36), index=True)
    tenant_id: Mapped[str] = mapped_column(String(120))
    token: Mapped[str] = mapped_column(String(64))
    entity_type: Mapped[str] = mapped_column(String(32))
    value_encrypted: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


def build_fernet(vault_key: str) -> Fernet:
    """Build the Fernet cipher from VAULT_KEY. Refuses empty/missing keys —
    a privacy engine with a default key is a privacy engine with no key."""
    if not vault_key:
        raise RuntimeError(
            "VAULT_KEY is not set. The privacy engine refuses to start without "
            "an explicit encryption key (generate one: "
            "python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\")."
        )
    return Fernet(vault_key.encode("utf-8"))


class TokenVault:
    """Async Postgres-backed vault."""

    def __init__(self, engine: AsyncEngine, fernet: Fernet) -> None:
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)
        self._fernet = fernet

    async def store(
        self, request_id: str, tenant_id: str, token_map: dict[str, str], entity_types: dict[str, str]
    ) -> None:
        """Persist a request's token->value mapping (values encrypted).

        `entity_types` maps token -> entity type (for audit/ops queries that
        must never decrypt values).
        """
        now = datetime.now(timezone.utc)
        async with self._sessions() as session:
            for token, value in token_map.items():
                session.add(
                    TokenVaultRow(
                        request_id=request_id,
                        tenant_id=tenant_id,
                        token=token,
                        entity_type=entity_types.get(token, "UNKNOWN"),
                        value_encrypted=self._fernet.encrypt(value.encode("utf-8")),
                        created_at=now,
                        expires_at=now + RETENTION,
                    )
                )
            await session.commit()

    async def load(self, request_id: str) -> dict[str, str]:
        """Return token -> decrypted value for one request ({} if none)."""
        async with self._sessions() as session:
            rows = (
                await session.execute(
                    select(TokenVaultRow).where(TokenVaultRow.request_id == request_id)
                )
            ).scalars()
            return {
                row.token: self._fernet.decrypt(row.value_encrypted).decode("utf-8")
                for row in rows
            }

    async def purge_expired(self) -> int:
        """Delete rows past expires_at; returns count removed."""
        async with self._sessions() as session:
            result = await session.execute(
                delete(TokenVaultRow).where(
                    TokenVaultRow.expires_at < datetime.now(timezone.utc)
                )
            )
            await session.commit()
            return int(result.rowcount or 0)


class InMemoryVault:
    """Test double with the same surface as TokenVault (no encryption — it
    never persists anything; used only inside test processes)."""

    def __init__(self) -> None:
        self.data: dict[str, dict[str, str]] = {}
        self.fail_store = False  # flip to simulate a vault write failure (F3)
        self.fail_load = False   # flip to simulate a vault read failure (F4)

    async def store(
        self, request_id: str, tenant_id: str, token_map: dict[str, str], entity_types: dict[str, str]
    ) -> None:
        if self.fail_store:
            raise RuntimeError("simulated vault write failure")
        self.data.setdefault(request_id, {}).update(token_map)

    async def load(self, request_id: str) -> dict[str, str]:
        if self.fail_load:
            raise RuntimeError("simulated vault read failure")
        return dict(self.data.get(request_id, {}))

    async def purge_expired(self) -> int:
        return 0
