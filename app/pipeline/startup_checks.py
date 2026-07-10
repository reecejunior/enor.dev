"""Startup safety checks (Phase 8, failure modes F7/F8).

Called at application start. Enforces:
  * F7 — an ACTIVE deployment refuses to start with an invalid or empty ACTIVE
    ruleset (never enforce silently on no rules). SHADOW may start (observe) but
    the caller logs a prominent warning.
  * F8 — required secrets present (VAULT_KEY when privacy is enabled). The vault
    already refuses to build without a key; this surfaces it at startup.
"""

from __future__ import annotations

import logging

from app.pipeline.contracts import Mode

logger = logging.getLogger("enorai.startup")


class StartupError(RuntimeError):
    """Raised when the app must refuse to start (fail-closed at boot)."""


def verify_active_ready(mode: Mode) -> None:
    """F7: in ACTIVE, require a loadable, non-empty ACTIVE ruleset."""
    from app.rules.validate_rulebook import load_rulebook

    try:
        book = load_rulebook()
    except Exception as exc:  # malformed rulebook
        if mode is Mode.ACTIVE:
            raise StartupError(
                f"refusing to start in ACTIVE: rulebook is invalid ({type(exc).__name__})"
            ) from None
        logger.warning("rulebook failed to load; SHADOW start permitted (observe-only): %s", exc)
        return

    active = book.active()
    if not active:
        if mode is Mode.ACTIVE:
            raise StartupError(
                "refusing to start in ACTIVE: the rulebook has zero ACTIVE rules "
                "(never enforce on an empty ruleset)"
            )
        logger.warning("rulebook has zero ACTIVE rules; SHADOW start permitted")


def verify_secrets(*, privacy_enabled: bool, vault_key: str) -> None:
    """F8: required secrets present. Delegates to the vault's no-default-key rule."""
    if privacy_enabled:
        from app.privacy.vault import build_fernet

        build_fernet(vault_key)  # raises RuntimeError if empty — no default key, ever
