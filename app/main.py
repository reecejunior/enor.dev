"""EnorAI gateway — Phase 1 walking skeleton (Component 1 + 4 + 7 slice).

A reverse proxy that does no safety work yet: OpenAI-compatible endpoint →
provider adapter → real LLM → response back → one audit row per request
(errors included). Every later component is a checkpoint added to this pipe.

Wiring: `create_app()` accepts injected provider/repository for tests; in
production the lifespan builds the Postgres repository (creating tables on
startup) and the OpenAI-compatible adapter from settings.
"""

from __future__ import annotations

import asyncio
import logging
import sys
import time
from contextlib import asynccontextmanager
from uuid import uuid4

if sys.platform == "win32":
    # psycopg async cannot run on Windows' default ProactorEventLoop; select the
    # selector loop before uvicorn creates one. No effect on Linux/containers.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import create_async_engine

from app.api.openai_schemas import ChatCompletionRequest
from app.api.schemas import ErrorResponse, HealthResponse, ModeResponse
from app.audit.records import RequestAuditRecord, sha256_of
from app.audit.repository import AuditRepository, PostgresAuditRepository
from app.core.config import Settings, get_settings
from app.core.contracts import Mode
from app.llm.openai_provider import OpenAIProvider
from app.llm.provider import LLMProvider, ProviderError, ProviderErrorKind

APP_VERSION = "0.2.0"
AUDITED_PATH = "/v1/chat/completions"

logger = logging.getLogger("enorai")


def _last_user_text(messages) -> str:
    """Extract the last user message's text for the guard pipeline. Non-string
    content (OpenAI content-part arrays) is coerced to a string safely."""
    for m in reversed(messages):
        if m.role == "user":
            return m.content if isinstance(m.content, str) else str(m.content)
    return ""

_PROVIDER_ERROR_MAP = {
    ProviderErrorKind.TIMEOUT: (504, "upstream_timeout"),
    ProviderErrorKind.UPSTREAM: (502, "upstream_unavailable"),
    ProviderErrorKind.BAD_REQUEST: (400, "upstream_rejected_request"),
}


def create_app(
    settings: Settings | None = None,
    provider: LLMProvider | None = None,
    audit_repo: AuditRepository | None = None,
    guarded_proxy: object | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    injected = (provider, audit_repo)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        prov, repo = injected
        engine = None
        if repo is None:
            engine = create_async_engine(settings.audit_db_url)
            repo = PostgresAuditRepository(engine)
            await repo.create_tables()
        if prov is None:
            prov = OpenAIProvider(
                base_url=settings.llm_base_url,
                api_key=settings.llm_api_key,
                default_model=settings.llm_model,
                timeout_s=settings.llm_timeout_s,
                max_retries=settings.llm_max_retries,
            )
        if settings.privacy_enabled:
            # Refuses to start without VAULT_KEY (vault.build_fernet raises) —
            # no default key, ever.
            from app.privacy.vault import build_fernet

            app.state.vault_fernet = build_fernet(settings.vault_key)
        app.state.provider = prov
        app.state.audit_repo = repo
        app.state.settings = settings

        # Phase 8: build the guarded pipeline (runner consolidation) if enabled.
        if guarded_proxy is not None:
            app.state.guarded_proxy = guarded_proxy  # injected (tests)
        elif settings.pipeline_enabled:
            from app.pipeline.contracts import Mode as PMode
            from app.pipeline.failures import Chaos
            from app.pipeline.runner import GuardedProxy
            from app.pipeline.startup_checks import verify_active_ready, verify_secrets
            from app.privacy.analyzer import AnalyzerFactory
            from app.privacy.vault import Fernet, TokenVault

            pmode = PMode(settings.enorai_mode.value.lower())
            verify_secrets(privacy_enabled=True, vault_key=settings.vault_key)
            verify_active_ready(pmode)  # F7: refuse ACTIVE on an empty/invalid ruleset
            vault_engine = create_async_engine(settings.audit_db_url)
            app.state.pipeline_engine = vault_engine
            vault = TokenVault(vault_engine, Fernet(settings.vault_key.encode("utf-8")))
            app.state.guarded_proxy = GuardedProxy(
                analyzer=AnalyzerFactory.build(), vault=vault, provider=prov,
                chaos=Chaos.from_env(),
            )
        yield
        await prov.aclose()
        for attr in ("dashboard_engine", "pipeline_engine"):
            eng = getattr(app.state, attr, None)
            if eng is not None:
                await eng.dispose()
        if engine is not None:
            await engine.dispose()

    app = FastAPI(
        title="EnorAI",
        summary="Healthcare AI safety middleware — reverse proxy between clinical apps and LLMs.",
        version=APP_VERSION,
        lifespan=lifespan,
    )

    # Read-only review dashboard (Phase 7): mounted at /dashboard/* + /dashboard/ui.
    # Reads the audit store ONLY, via its own read-only engine; key-gated. Routes
    # are registered at construction time (not in lifespan). The engine connects
    # lazily on first dashboard request, so this is inert for the proxy path/tests.
    from app.dashboard.api import mount_dashboard
    from app.dashboard.repository import PostgresDashboardRepository

    app.state.dashboard_engine = create_async_engine(settings.audit_db_url)
    mount_dashboard(app, PostgresDashboardRepository(app.state.dashboard_engine))

    # Internal Engine API (Phase 9): exposes the real privacy/risk/rules engines
    # to the public API gateway (enorAi_dev_backend) at /engine/v1/*, service-key
    # protected. Off by default (building the analyzer loads the spaCy model).
    if settings.engine_api_enabled:
        from app.public_engine.api import mount_engine_api

        mount_engine_api(app)

    @app.middleware("http")
    async def audit_middleware(request: Request, call_next):
        """One audit row per proxied request — success, refusal, or failure alike."""
        if request.url.path != AUDITED_PATH:
            return await call_next(request)

        request_id = str(uuid4())
        request.state.request_id = request_id
        request.state.audit = {}  # handler enriches this as it learns more
        start = time.perf_counter()

        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception:
            logger.exception("unhandled error in proxy path request_id=%s", request_id)
            response = JSONResponse(
                status_code=500,
                content=ErrorResponse(error="internal_error", request_id=request_id).model_dump(),
            )
            status_code = 500
            request.state.audit.setdefault("error", "internal_error")

        latency_ms = round((time.perf_counter() - start) * 1000, 3)
        audit: dict = request.state.audit
        record = RequestAuditRecord(
            request_id=request_id,
            client_id=request.headers.get("x-client-id", "unknown"),
            mode=request.app.state.settings.enorai_mode,
            endpoint=AUDITED_PATH,
            prompt_sha256=audit.get("prompt_sha256"),
            response_sha256=audit.get("response_sha256"),
            llm_provider=audit.get("llm_provider"),
            llm_model=audit.get("llm_model"),
            status_code=status_code,
            action=audit.get("action", "error" if status_code >= 400 else "allow"),
            error=audit.get("error"),
            latency_ms=latency_ms,
        )
        try:
            await request.app.state.audit_repo.insert_request(record)
        except Exception:
            logger.exception("AUDIT WRITE FAILED request_id=%s", request_id)
            if request.app.state.settings.enorai_mode is Mode.ACTIVE:
                # An unauditable decision is an invalid decision (ARCH §7): fail closed.
                return JSONResponse(
                    status_code=503,
                    content=ErrorResponse(
                        error="safety_dependency_unavailable", request_id=request_id
                    ).model_dump(),
                    headers={"X-EnorAI-Request-Id": request_id},
                )
            # SHADOW: log loudly, do not interrupt (enforcement is earned, not assumed).

        response.headers["X-EnorAI-Request-Id"] = request_id
        return response

    @app.post("/v1/chat/completions")
    async def chat_completions(body: ChatCompletionRequest, request: Request) -> JSONResponse:
        audit: dict = request.state.audit
        settings_ = request.app.state.settings
        provider_: LLMProvider = request.app.state.provider

        audit["prompt_sha256"] = sha256_of([m.model_dump() for m in body.messages])
        audit["llm_provider"] = provider_.name
        audit["llm_model"] = body.model or settings_.llm_model

        if body.stream:
            audit.update(action="error", error="stream_not_supported")
            return JSONResponse(
                status_code=400,
                content=ErrorResponse(
                    error="stream_not_supported",
                    request_id=request.state.request_id,
                    detail="Streaming responses are not yet supported by EnorAI.",
                ).model_dump(),
            )

        # Phase 8: guarded pipeline path (fail-closed). Off unless pipeline_enabled.
        guarded = getattr(request.app.state, "guarded_proxy", None)
        if guarded is not None:
            from app.pipeline.contracts import Mode as _Mode

            outcome = await guarded.process(
                request_id=request.state.request_id,
                tenant_id=request.headers.get("x-client-id", "unknown"),
                mode=_Mode(settings_.enorai_mode.value.lower()),
                prompt=_last_user_text(body.messages),
                upstream_payload=body.upstream_payload(settings_.llm_model),
            )
            blocked = bool(outcome.failure) or outcome.body.get("enorai", {}).get("blocked", False)
            audit.update(action="fallback_replace" if blocked else "allow",
                         error=outcome.failure)
            return JSONResponse(status_code=outcome.http_status, content=outcome.body)

        try:
            upstream = await provider_.chat_completion(body.upstream_payload(settings_.llm_model))
        except ProviderError as exc:
            status, error_code = _PROVIDER_ERROR_MAP[exc.kind]
            audit.update(action="error", error=f"{error_code}: {exc.detail[:200]}")
            return JSONResponse(
                status_code=status,
                content=ErrorResponse(
                    error=error_code, request_id=request.state.request_id
                ).model_dump(),
            )

        audit["response_sha256"] = sha256_of(upstream)
        audit["action"] = "allow"  # no safety checks yet — the skeleton lets everything flow
        audit["llm_model"] = upstream.get("model", audit["llm_model"])
        return JSONResponse(content=upstream)

    @app.get("/v1/health", response_model=HealthResponse)
    async def health(request: Request) -> HealthResponse:
        settings_ = request.app.state.settings
        audit_ok = await request.app.state.audit_repo.ping()
        return HealthResponse(
            status="ok" if audit_ok else "degraded",
            mode=settings_.enorai_mode,
            version=APP_VERSION,
            dependencies={
                "audit_store": "ok" if audit_ok else "unavailable",
                "llm_provider": "configured" if settings_.llm_api_key else "no_api_key",
                "redis": "not_wired",  # Stage 2
            },
        )

    @app.get("/v1/mode", response_model=ModeResponse)
    def get_mode(request: Request) -> ModeResponse:
        return ModeResponse(mode=request.app.state.settings.enorai_mode)

    return app


app = create_app()
