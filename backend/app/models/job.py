import uuid

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import TimestampMixin, UuidPrimaryKeyMixin
from app.models.enums import JobStatus, JobType


class JobRecord(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "job_records"

    type: Mapped[JobType] = mapped_column(Enum(JobType, native_enum=False), nullable=False)
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, native_enum=False), nullable=False, default=JobStatus.QUEUED
    )
    mock_mode: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # RBAC scope for the polling endpoint.
    clinic_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=True, index=True
    )
    assessment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), nullable=True, index=True
    )
    care_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("care_plans.id", ondelete="CASCADE"), nullable=True, index=True
    )
    # Machine code only — no PHI, no raw messages.
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Result payload surfaced via GET /api/v1/jobs/{id} on success.
    result: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
