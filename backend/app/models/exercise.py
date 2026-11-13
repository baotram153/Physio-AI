import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import TimestampMixin, UuidPrimaryKeyMixin
from app.models.enums import ExerciseStatus


class Exercise(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "exercises"

    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    body_regions: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    instructions: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    # Key into the parameterized SVG rig (push/pull/hinge/hold_isometric/rotate/brace).
    illustration_key: Mapped[str] = mapped_column(String(50), nullable=False)
    equipment: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    precautions: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    # Prescription parameters — the clamping boundary for AI-generated dosages.
    min_sets: Mapped[int] = mapped_column(Integer, nullable=False)
    max_sets: Mapped[int] = mapped_column(Integer, nullable=False)
    min_reps: Mapped[int] = mapped_column(Integer, nullable=False)
    max_reps: Mapped[int] = mapped_column(Integer, nullable=False)
    min_hold_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_hold_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    min_rest_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    max_rest_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    progression_rules: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    evidence_references: Mapped[list[str]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    status: Mapped[ExerciseStatus] = mapped_column(
        Enum(ExerciseStatus, native_enum=False),
        nullable=False,
        default=ExerciseStatus.DRAFT,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
