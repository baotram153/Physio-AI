"""patients: profile + onboarding_state JSONB columns (task 5)

Onboarding wizard state (plan §6.2): `profile` holds the "profile basics"
step payload; `onboarding_state` records which steps the patient already
saved ({"savedSteps": [...]}) so the wizard is resumable and "skipped
(empty) but saved" is distinguishable from "never visited". Existing rows
default to empty objects.

Revision ID: b41a6ef08c2d
Revises: e7c2a1f04d63
Create Date: 2026-11-14 09:40:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "b41a6ef08c2d"
down_revision: str | None = "e7c2a1f04d63"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "patients",
        sa.Column("profile", JSONB(), nullable=False, server_default="{}"),
    )
    op.add_column(
        "patients",
        sa.Column("onboarding_state", JSONB(), nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    op.drop_column("patients", "onboarding_state")
    op.drop_column("patients", "profile")
