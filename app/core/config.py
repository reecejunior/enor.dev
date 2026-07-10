"""Runtime configuration. Every value comes from the environment / .env —
see .env.example (the committed template) and docs/07-deployment-and-operations.md §2.

Defaults are deliberately safe: mode defaults to SHADOW (ADR-004) so a fresh
deployment can never block anyone by accident.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.contracts import Mode


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    enorai_mode: Mode = Mode.SHADOW
    enorai_api_key: str = "change-me"

    llm_provider: str = "openai"
    llm_base_url: str = "https://api.openai.com/v1"  # any OpenAI-compatible endpoint (ADR-007)
    llm_api_key: str = ""          # secret — never logged (THREAT TH-22)
    llm_model: str = ""
    llm_timeout_s: int = 30
    llm_max_retries: int = 2

    redis_url: str = "redis://localhost:6379/0"
    token_ttl_s: int = 900

    audit_db_url: str = "postgresql+psycopg://enorai:enorai@localhost:5432/enorai"
    log_level: str = "INFO"

    # Phase 2 privacy engine. No default VAULT_KEY, ever — when the privacy
    # engine is enabled, startup fails hard without an explicit key.
    privacy_enabled: bool = False  # flips to True when stages are wired into the proxy path
    vault_key: str = ""

    # Phase 7 dashboard placeholder auth (real SSO/RBAC is a later phase).
    dashboard_api_key: str = "dev-dashboard-key"

    # Phase 8: guarded pipeline on the live proxy path (runner consolidation).
    # Off by default; when on, /v1/chat/completions runs the full guard pipeline
    # with fail-closed semantics. Requires privacy_enabled + VAULT_KEY.
    pipeline_enabled: bool = False
    pipeline_timeout_ms: int = 30000

    # Phase 9: internal Engine API (Component integration). Exposes the real
    # privacy + risk + clinical-rules engines as stateless /engine/v1/* endpoints
    # for the public API gateway (enorAi_dev_backend) to call. Service-key
    # protected; off by default (building the analyzer loads the spaCy model).
    engine_api_enabled: bool = False
    engine_service_key: str = ""   # shared secret with the API gateway; fail-closed if empty


@lru_cache
def get_settings() -> Settings:
    return Settings()
