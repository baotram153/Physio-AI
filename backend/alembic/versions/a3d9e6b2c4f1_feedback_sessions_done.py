"""feedback.sessions_done

Plan §3: one Feedback row per (plan_item_id, date); items prescribed several
times a day record the day's session count within that row.

Revision ID: a3d9e6b2c4f1
Revises: f5e8a2c31b7d
Create Date: 2026-12-03 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a3d9e6b2c4f1"
down_revision: str | None = "f5e8a2c31b7d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("feedback", sa.Column("sessions_done", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("feedback", "sessions_done")
