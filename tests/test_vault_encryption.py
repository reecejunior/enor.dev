"""Vault encryption-at-rest + purge (Phase 8, Step 4).

Proves, against real Postgres, that PII values are ciphertext at rest (a raw
column dump never contains the plaintext) and that purge actually deletes
expired mappings. Skips cleanly if Postgres is unreachable (CI provides it).
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.audit.models import Base
from app.privacy.vault import TokenVault

DB_URL = os.environ.get("AUDIT_DB_URL",
                        "postgresql+psycopg://enorai:enorai@127.0.0.1:55432/enorai")
PLAINTEXT_PII = "Tendai Moyo"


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


@pytest.mark.asyncio
async def test_pii_is_ciphertext_at_rest(engine, vault):
    rid = str(uuid.uuid4())
    await vault.store(rid, "t", {"<PERSON_1>": PLAINTEXT_PII}, {"<PERSON_1>": "PERSON"})

    # Raw dump of the stored bytes — must be ciphertext, never the plaintext.
    async with engine.connect() as conn:
        raw = (await conn.execute(
            text("SELECT value_encrypted FROM token_vault WHERE request_id = :r"),
            {"r": rid})).scalar_one()
    raw_bytes = bytes(raw)
    assert PLAINTEXT_PII.encode() not in raw_bytes
    assert b"Tendai" not in raw_bytes
    assert raw_bytes.startswith(b"gAAAA")  # Fernet token prefix
    # ...but still decryptable through the vault
    assert (await vault.load(rid))["<PERSON_1>"] == PLAINTEXT_PII


@pytest.mark.asyncio
async def test_purge_deletes_expired_rows(engine, vault):
    rid = str(uuid.uuid4())
    await vault.store(rid, "t", {"<PHONE_1>": "0772 334 556"}, {"<PHONE_1>": "PHONE"})
    async with engine.begin() as conn:
        await conn.execute(
            text("UPDATE token_vault SET expires_at = :past WHERE request_id = :r"),
            {"past": datetime.now(timezone.utc) - timedelta(hours=1), "r": rid})
    removed = await vault.purge_expired()
    assert removed >= 1
    assert await vault.load(rid) == {}  # gone


@pytest.mark.asyncio
async def test_purge_keeps_unexpired_rows(engine, vault):
    rid = str(uuid.uuid4())
    await vault.store(rid, "t", {"<MRN_1>": "PGH-2026-04517"}, {"<MRN_1>": "MRN"})
    await vault.purge_expired()
    assert (await vault.load(rid))["<MRN_1>"] == "PGH-2026-04517"  # 24h TTL, still present
