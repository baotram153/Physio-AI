import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Index, Integer, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import TimestampMixin, UuidPrimaryKeyMixin
from app.models.enums import AuthorType, CarePlanStatus


class CarePlan(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "care_plans"
    __table_args__ = (
        # At most one APPROVED plan per patient, enforced in the database —
        # even an app-level bug cannot produce two live plans.
        Index(
            "uq_care_plans_one_approved_per_patient",
            "patient_id",
            unique=True,
            postgresql_where=text("status = 'APPROVED'"),
        ),
    )

    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    clinician_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status: Mapped[CarePlanStatus] = mapped_column(
        Enum(CarePlanStatus, native_enum=False),
        nullable=False,
        default=CarePlanStatus.DRAFT,
    )
    review_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Optimistic-lock column: a second concurrent save/approve fails loudly.
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class PlanItem(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "plan_items"

    care_plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("care_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exercise_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("exercises.id", ondelete="RESTRICT"), nullable=False
    )
    # Version snapshot so catalogue edits never mutate an existing plan.
    exercise_version: Mapped[int] = mapped_column(Integer, nullable=False)
    exercise_snapshot: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    # {sets, reps, holdSeconds?, restSeconds, sessionsPerDay?}
    dosage: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    # Weekly model: which days (0=Mon … 6=Sun) the exercise appears on the Today view.
    schedule_days: Mapped[list[int]] = mapped_column(JSONB, default=list, nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    cautions: Mapped[str | None] = mapped_column(Text, nullable=True)
    progression_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class PlanRevision(Base, UuidPrimaryKeyMixin):
    __tablename__ = "plan_revisions"

    care_plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("care_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    author_type: Mapped[AuthorType] = mapped_column(
        Enum(AuthorType, native_enum=False), nullable=False
    )
    author_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    # Natural-language instruction from the clinician (alternative flow 6).
    clinician_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Immutable snapshot of the plan items at this revision.
    snapshot: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    # Structured diff vs the previous revision, computed server-side.
    diff: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )


class PlanApproval(Base, UuidPrimaryKeyMixin):
    __tablename__ = "plan_approvals"

    care_plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("care_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    approved_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    approved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )
    # Approval is immutable and recorded separately from edits.
    snapshot_revision_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("plan_revisions.id", ondelete="SET NULL"), nullable=True
    )
