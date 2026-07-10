"""Standalone ASGI entrypoint for the read-only dashboard.

Run locally:
  .venv/Scripts/python -m uvicorn app.dashboard.asgi:app --port 8100
  (Windows: use scripts/run_gateway-style selector loop if psycopg async is used)

Serves the read-only API at /dashboard/* and the built UI at /dashboard/ui/.
Reads the audit store (AUDIT_DB_URL) only — no vault, no detokenizer, no writes.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.dashboard.api import mount_dashboard
from app.dashboard.repository import PostgresDashboardRepository


@asynccontextmanager
async def _lifespan(app: FastAPI):
    engine = create_async_engine(get_settings().audit_db_url)
    mount_dashboard(app, PostgresDashboardRepository(engine))
    yield
    await engine.dispose()


app = FastAPI(title="EnorAI Review Console", summary="Read-only audit viewer.",
              lifespan=_lifespan)
