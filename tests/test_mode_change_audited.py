"""Flipping mode is deliberate and audited (constraint 5)."""

from __future__ import annotations

import pytest

from app.config.tenant_mode import InMemoryModeStore
from app.pipeline.contracts import Mode


@pytest.mark.asyncio
async def test_flip_to_active_writes_audit_event():
    store = InMemoryModeStore()
    await store.set_mode("hospital-a", Mode.ACTIVE, actor="dr.admin", acknowledge_active=True)
    assert len(store.changes) == 1
    change = store.changes[0]
    assert change["tenant_id"] == "hospital-a"
    assert change["old_mode"] == "shadow"
    assert change["new_mode"] == "active"
    assert change["actor"] == "dr.admin"
    assert change["timestamp"]


@pytest.mark.asyncio
async def test_active_requires_acknowledgement():
    store = InMemoryModeStore()
    with pytest.raises(ValueError, match="acknowledge_active"):
        await store.set_mode("hospital-a", Mode.ACTIVE, actor="admin")  # no ack
    assert await store.resolve("hospital-a") is Mode.SHADOW  # unchanged


@pytest.mark.asyncio
async def test_mode_change_requires_actor():
    store = InMemoryModeStore()
    with pytest.raises(ValueError, match="actor"):
        await store.set_mode("hospital-a", Mode.SHADOW, actor="")


@pytest.mark.asyncio
async def test_revert_to_shadow_is_audited_and_needs_no_ack():
    store = InMemoryModeStore()
    await store.set_mode("h", Mode.ACTIVE, actor="admin", acknowledge_active=True)
    await store.set_mode("h", Mode.SHADOW, actor="admin")  # revert, no ack needed
    assert await store.resolve("h") is Mode.SHADOW
    assert store.changes[-1]["old_mode"] == "active"
    assert store.changes[-1]["new_mode"] == "shadow"
