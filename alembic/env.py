"""Alembic environment — sync migrations against AUDIT_DB_URL.

The app uses the async psycopg dialect at runtime; migrations run on the sync
side of the same driver (SQLAlchemy's psycopg dialect supports both), so no
second driver is needed.
"""

from __future__ import annotations

import os

from alembic import context
from sqlalchemy import create_engine

DB_URL = os.environ.get(
    "AUDIT_DB_URL", "postgresql+psycopg://enorai:enorai@127.0.0.1:55432/enorai"
)

# Autogenerate support is intentionally not configured (target_metadata=None):
# Phase 2 migrations are written by hand and reviewed.
target_metadata = None


def run_migrations_offline() -> None:
    context.configure(url=DB_URL, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(DB_URL)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
