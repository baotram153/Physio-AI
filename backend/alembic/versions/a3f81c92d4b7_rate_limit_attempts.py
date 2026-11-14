"""rate_limit_attempts table (Postgres-backed login rate limiting, plan §7)

One row per failed rate-limited action. Rows are transient bookkeeping, not
audit history: they are deleted on successful login and may be pruned.

Revision ID: a3f81c92d4b7
Revises: c21f4ccbe0af
Create Date: 2026-11-13 16:58:41.204118
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a3f81c92d4b7"
down_revision: str | None = "c21f4ccbe0af"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "rate_limit_attempts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.String(length=320), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rate_limit_attempts")),
    )
    op.create_index(
        op.f("ix_rate_limit_attempts_key"), "rate_limit_attempts", ["key"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_rate_limit_attempts_key"), table_name="rate_limit_attempts")
    op.drop_table("rate_limit_attempts")
