"""SQLAlchemy table definitions for the audit store (PostgreSQL — ADR-006).

Shapes are governed by docs/05-data-and-logging-schema.md; this module is the
executable form. `audit_stage_events` is created now (schema is a locked
Phase 0 contract, DATA §3a) and starts receiving rows when guard stages land.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class AuditRequestRow(Base):
    """One row per request through the gateway (DATA §3, skeleton slice)."""

    __tablename__ = "audit_requests"

    request_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    client_id: Mapped[str] = mapped_column(String(120), default="unknown")
    mode: Mapped[str] = mapped_column(String(10))
    endpoint: Mapped[str] = mapped_column(String(120))
    prompt_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    response_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    llm_provider: Mapped[str | None] = mapped_column(String(60), nullable=True)
    llm_model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status_code: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(20), index=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[float] = mapped_column(Float)


class AuditStageEventRow(Base):
    """One row per stage decision (DATA §3a — locked Phase 0 contract)."""

    __tablename__ = "audit_stage_events"

    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(36), index=True)
    client_id: Mapped[str] = mapped_column(String(120))
    mode: Mapped[str] = mapped_column(String(10))
    stage: Mapped[str] = mapped_column(String(60), index=True)
    direction: Mapped[str] = mapped_column(String(10))
    verdict: Mapped[str] = mapped_column(String(10), index=True)
    would_have_blocked: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    latency_ms: Mapped[float] = mapped_column(Float)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
