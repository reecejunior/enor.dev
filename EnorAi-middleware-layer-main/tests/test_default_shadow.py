"""Default-safety: unknown tenant / malformed config / resolution error all
resolve to SHADOW — never ACTIVE by accident (constraint 2)."""

from __future__ import annotations

import pytest

from app.config.tenant_mode import DEFAULT_MODE, InMemoryModeStore, _coerce_mode
from app.pipeline.contracts import Mode


def test_default_mode_is_shadow():
    assert DEFAULT_MODE is Mode.SHADOW


@pytest.mark.asyncio
async def test_unknown_tenant_resolves_shadow():
    store = InMemoryModeStore()
    assert await store.resolve("never-configured") is Mode.SHADOW


@pytest.mark.asyncio
async def test_resolution_error_resolves_shadow():
    store = InMemoryModeStore()
    store.fail_resolve = True
    assert await store.resolve("any") is Mode.SHADOW


@pytest.mark.parametrize("raw", [None, "", "  ", "ACTIVEE", "on", "true", "1", "enabled", "xyz"])
def test_malformed_mode_strings_coerce_to_shadow(raw):
    assert _coerce_mode(raw) is Mode.SHADOW


@pytest.mark.parametrize("raw,expected", [
    ("active", Mode.ACTIVE), ("ACTIVE", Mode.ACTIVE), (" Active ", Mode.ACTIVE),
    ("shadow", Mode.SHADOW), ("SHADOW", Mode.SHADOW),
])
def test_valid_mode_strings_parse(raw, expected):
    assert _coerce_mode(raw) is expected


@pytest.mark.asyncio
async def test_configured_active_tenant_resolves_active():
    store = InMemoryModeStore()
    await store.set_mode("hospital-a", Mode.ACTIVE, actor="admin", acknowledge_active=True)
    assert await store.resolve("hospital-a") is Mode.ACTIVE
    # A different, unconfigured tenant is still SHADOW.
    assert await store.resolve("hospital-b") is Mode.SHADOW
