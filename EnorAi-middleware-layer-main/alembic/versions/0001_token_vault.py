"""Create the token_vault table (Phase 2 privacy engine).

Revision ID: 0001_token_vault
Revises: None (first migration; pre-existing tables are still created by
metadata.create_all at startup — consolidation into Alembic is a known
follow-up, noted in docs/phase2_report.md)
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_token_vault"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "token_vault",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("request_id", sa.String(36), nullable=False, index=True),
        sa.Column("tenant_id", sa.String(120), nullable=False),
        sa.Column("token", sa.String(64), nullable=False),
        sa.Column("entity_type", sa.String(32), nullable=False),
        sa.Column("value_encrypted", sa.LargeBinary, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.UniqueConstraint("request_id", "token", name="uq_token_vault_request_token"),
    )


def downgrade() -> None:
    op.drop_table("token_vault")
