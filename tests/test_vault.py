"""Token vault tests — encryption at rest, purge, uniqueness, VAULT_KEY refusal.

These run against the real Postgres from docker-compose (127.0.0.1:55432 by
default, or AUDIT_DB_URL); they SKIP with a clear message when it is
unreachable (CI provides a postgres service; locally: `docker compose up -d
postgres`). Skipping keeps unit runs green without weakening the contract —
the eval gate and CI both execute these.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine

from app.audit.models import Base
from app.privacy.vault import TokenVault, TokenVaultRow, build_fernet

DB_URL = os.environ.get(
    "AUDIT_DB_URL", "postgresql+psycopg://enorai:enorai@127.0.0.1:55432/enorai"
)
SECRET_NAME = "Tendai Moyo"  # synthetic; used to prove absence in raw bytes


@pytest_asyncio.fixture
async def engine():
    eng = create_async_engine(DB_URL)
    try:
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    except Exception:
        await eng.dispose()
        pytest.skip("Postgres unreachable — start it with: docker compose up -d postgres")
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def vault(engine):
    return TokenVault(engine, Fernet(Fernet.generate_key()))


def rid() -> str:
    return str(uuid.uuid4())


@pytest.mark.asyncio
class TestVault:
    async def test_encryption_at_rest(self, engine, vault):
        request_id = rid()
        await vault.store(request_id, "tenant-a", {"<PERSON_1>": SECRET_NAME},
                          {"<PERSON_1>": "PERSON"})
        async with engine.connect() as conn:
            row = (await conn.execute(
                text("SELECT token, entity_type, value_encrypted FROM token_vault "
                     "WHERE request_id = :r"), {"r": request_id})).one()
        raw_dump = repr(tuple(row))
        assert SECRET_NAME not in raw_dump                      # not in any column as text
        assert SECRET_NAME.encode() not in bytes(row.value_encrypted)  # nor in the ciphertext bytes
        assert (await vault.load(request_id))["<PERSON_1>"] == SECRET_NAME  # but decryptable

    async def test_load_unknown_request_is_empty(self, vault):
        assert await vault.load(rid()) == {}

    async def test_uniqueness_constraint(self, engine, vault):
        request_id = rid()
        await vault.store(request_id, "t", {"<MRN_1>": "PGH-2026-04517"}, {"<MRN_1>": "MRN"})
        with pytest.raises(IntegrityError):
            await vault.store(request_id, "t", {"<MRN_1>": "PGH-2026-99999"}, {"<MRN_1>": "MRN"})

    async def test_purge_expired(self, engine, vault):
        request_id = rid()
        await vault.store(request_id, "t", {"<PHONE_1>": "0772 334 556"}, {"<PHONE_1>": "PHONE"})
        # Force-expire the row, then purge.
        async with engine.begin() as conn:
            await conn.execute(
                text("UPDATE token_vault SET expires_at = :past WHERE request_id = :r"),
                {"past": datetime.now(timezone.utc) - timedelta(hours=1), "r": request_id})
        assert await vault.purge_expired() >= 1
        assert await vault.load(request_id) == {}


class TestVaultKeyRequirement:
    def test_build_fernet_refuses_empty_key(self):
        with pytest.raises(RuntimeError, match="VAULT_KEY"):
            build_fernet("")

    def test_app_refuses_to_start_without_vault_key(self):
        from fastapi.testclient import TestClient

        from app.audit.repository import InMemoryAuditRepository
        from app.core.config import Settings
        from app.main import create_app
        from tests.test_api import NullProvider

        settings = Settings(privacy_enabled=True, vault_key="", llm_model="m")
        app = create_app(settings=settings, provider=NullProvider(),
                         audit_repo=InMemoryAuditRepository())
        with pytest.raises(RuntimeError, match="VAULT_KEY"):
            with TestClient(app):
                pass  # startup must fail before serving anything
