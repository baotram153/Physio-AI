"""plan_items archival + revision number uniqueness + transcript content type

Plan §3: feedback history must survive plan revisions, and Feedback references
plan_items.id with ON DELETE CASCADE — so superseded items are archived
(`is_active = false`) instead of deleted, and current-plan reads filter on
`is_active`. Revisions get a database-unique (care_plan_id, revision_number)
so concurrent jobs cannot silently duplicate numbers. Transcripts gain the
audio content type so the STT job can hand the gateway a correctly-named
file.

Revision ID: f5e8a2c31b7d
Revises: d9c4b170e8a2
Create Date: 2026-11-14 13:55:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f5e8a2c31b7d"
down_revision: str | None = "d9c4b170e8a2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "plan_items",
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.create_index(
        "ix_plan_items_is_active", "plan_items", ["is_active"]
    )
    op.create_unique_constraint(
        "uq_plan_revisions_care_plan_number",
        "plan_revisions",
        ["care_plan_id", "revision_number"],
    )
    op.add_column("transcripts", sa.Column("audio_content_type", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("transcripts", "audio_content_type")
    op.drop_constraint(
        "uq_plan_revisions_care_plan_number", "plan_revisions", type_="unique"
    )
    op.drop_index("ix_plan_items_is_active", table_name="plan_items")
    op.drop_column("plan_items", "is_active")
