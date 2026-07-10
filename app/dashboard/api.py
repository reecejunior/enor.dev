"""Read-only dashboard API (Phase 7) — exactly three GET endpoints.

All endpoints are GET, read-only, and behind a placeholder auth dependency
(a required `X-EnorAI-Dashboard-Key` header). There is NO write path here — no
POST/PUT/PATCH/DELETE, no pipeline mutation, no rule/mode editing. This is a
window, not an application.

Real SSO/RBAC is a later phase; the placeholder key exists only so the dashboard
is never accidentally exposed unauthenticated.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query

from app.core.config import get_settings
from app.dashboard.repository import DashboardRepository
from app.dashboard.schemas import OverviewResponse, RequestDetail, RequestListResponse
from app.dashboard.service import DashboardService

LIMIT_CAP = 200  # hard server-side cap so a huge audit table can't be dumped


def require_dashboard_key(
    x_enorai_dashboard_key: Optional[str] = Header(default=None),
) -> None:
    """Placeholder auth: require a matching internal key header. Fails closed if
    the configured key is empty (never accidentally unauthenticated)."""
    configured = get_settings().dashboard_api_key
    if not configured or x_enorai_dashboard_key != configured:
        raise HTTPException(status_code=401, detail="unauthorized")


def build_router(service: DashboardService) -> APIRouter:
    """Build the read-only router. Every route is GET and auth-guarded."""
    router = APIRouter(prefix="/dashboard", dependencies=[Depends(require_dashboard_key)])

    @router.get("/requests", response_model=RequestListResponse)
    async def list_requests(
        tenant_id: Optional[str] = None,
        mode: Optional[str] = None,
        verdict: Optional[str] = None,
        risk_tier: Optional[str] = None,
        from_: Optional[datetime] = Query(default=None, alias="from"),
        to: Optional[datetime] = None,
        limit: int = Query(default=50, ge=1),
        cursor: Optional[str] = None,
    ) -> RequestListResponse:
        # Hard server-side cap (clamped, not rejected) so a huge table can't be
        # dumped in one call.
        return await service.list_requests(
            tenant_id=tenant_id, mode=mode, verdict=verdict, risk_tier=risk_tier,
            date_from=from_, date_to=to, limit=min(limit, LIMIT_CAP), cursor=cursor)

    @router.get("/requests/{request_id}", response_model=RequestDetail)
    async def get_request(request_id: str) -> RequestDetail:
        detail = await service.get_request(request_id)
        if detail is None:
            raise HTTPException(status_code=404, detail="request not found")
        return detail

    @router.get("/overview", response_model=OverviewResponse)
    async def overview(
        tenant_id: Optional[str] = None,
        from_: Optional[datetime] = Query(default=None, alias="from"),
        to: Optional[datetime] = None,
    ) -> OverviewResponse:
        return await service.overview(tenant_id=tenant_id, date_from=from_, date_to=to)

    return router


def mount_dashboard(app: FastAPI, repo: DashboardRepository) -> None:
    """Attach the read-only dashboard router + UI to an existing app (used by the
    standalone app and by the main gateway)."""
    app.include_router(build_router(DashboardService(repo)))
    _mount_ui(app)


def create_dashboard_app(repo: DashboardRepository) -> FastAPI:
    """Standalone app hosting the read-only dashboard API (and, if built, the UI)."""
    app = FastAPI(title="EnorAI Review Dashboard", summary="Read-only audit viewer.")
    mount_dashboard(app, repo)
    return app


def _mount_ui(app: FastAPI) -> None:
    """Serve the built React SPA at /dashboard/ui if a dist/ exists (optional)."""
    from pathlib import Path

    from fastapi.staticfiles import StaticFiles

    dist = Path(__file__).resolve().parent / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/dashboard/ui", StaticFiles(directory=str(dist), html=True), name="ui")
