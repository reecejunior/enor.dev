"""Create tenant_config + mode_change_events tables (Phase 6 mode switch).

Revision ID: 0002_tenant_mode
Revises: 0001_token_vault
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_tenant_mode"
down_revision = "0001_token_vault"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenant_config",
        sa.Column("tenant_id", sa.String(120), primary_key=True),
        sa.Column("mode", sa.String(10), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_by", sa.String(120), nullable=False),
    )
    op.create_table(
        "mode_change_events",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.String(120), nullable=False, index=True),
        sa.Column("old_mode", sa.String(10), nullable=False),
        sa.Column("new_mode", sa.String(10), nullable=False),
        sa.Column("actor", sa.String(120), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, index=True),
    )


def downgrade() -> None:
    op.drop_table("mode_change_events")
    op.drop_table("tenant_config")
