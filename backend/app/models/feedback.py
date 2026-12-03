import uuid
from datetime import date

from sqlalchemy import Date, Enum, ForeignKey, Integer, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import TimestampMixin, UuidPrimaryKeyMixin
from app.models.enums import FeedbackCompletion


class Feedback(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "feedback"
    __table_args__ = (UniqueConstraint("plan_item_id", "date"),)

    # Feedback always references the PlanItem of the plan version it was
    # logged against — history survives plan revisions.
    plan_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("plan_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Patient-local calendar day, computed server-side (zoneinfo, DST-correct).
    date: Mapped[date] = mapped_column(Date, nullable=False)
    completion: Mapped[FeedbackCompletion] = mapped_column(
        Enum(FeedbackCompletion, native_enum=False), nullable=False
    )
    # Items prescribed more than once a day record the day's sessions here —
    # still one row per (plan_item_id, date) (plan §3).
    sessions_done: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sets_done: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reps_done: Mapped[int | None] = mapped_column(Integer, nullable=True)
    difficulty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    symptom_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    symptom_onset: Mapped[str | None] = mapped_column(Text, nullable=True)
    symptom_duration: Mapped[str | None] = mapped_column(Text, nullable=True)
    # [{type: MISSING_EQUIPMENT|..., note?}]
    barriers: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
