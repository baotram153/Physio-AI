"""patient_invitations timestamps become timezone-aware

The initial schema created expires_at / consumed_at as naive timestamps; the
invitation lifecycle compares them against tz-aware UTC now() (server-side,
plan §5 timezone rule), so the columns must be timestamptz. No data migration:
existing rows are interpreted as UTC (seeded databases contain no
invitations).

Revision ID: e7c2a1f04d63
Revises: a3f81c92d4b7
Create Date: 2026-11-13 17:14:02.551306
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e7c2a1f04d63"
down_revision: str | None = "a3f81c92d4b7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for column in ("expires_at", "consumed_at"):
        op.alter_column(
            "patient_invitations",
            column,
            type_=sa.DateTime(timezone=True),
            postgresql_using=f"{column} AT TIME ZONE 'UTC'",
        )


def downgrade() -> None:
    for column in ("expires_at", "consumed_at"):
        op.alter_column(
            "patient_invitations",
            column,
            type_=sa.DateTime(),
            postgresql_using=f"{column} AT TIME ZONE 'UTC'",
        )
