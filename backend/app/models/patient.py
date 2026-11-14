import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import TimestampMixin, UuidPrimaryKeyMixin
from app.models.enums import OnboardingStatus


class Patient(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "patients"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("clinics.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    # Linked user account — nullable until the patient consumes their invitation.
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    assigned_clinician_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Onboarding "profile basics" step (preferred name, date of birth, …).
    profile: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    # Wizard progress marker: {"savedSteps": [...]} — distinguishes
    # "skipped (saved empty)" from "never visited" so the wizard resumes
    # mid-way and skipped steps surface as clarification requests.
    onboarding_state: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    # Structured + free text; versioned so future updates are additive.
    history: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    goals: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    practical_limitations: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    previous_exercise_history: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    onboarding_status: Mapped[OnboardingStatus] = mapped_column(
        Enum(OnboardingStatus, native_enum=False),
        nullable=False,
        default=OnboardingStatus.PENDING,
    )
    # IANA name — drives Today-view scheduling (server-side, DST-correct).
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    missing_fields: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)


class PatientInvitation(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "patient_invitations"

    # Single-use token, stored hashed.
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    clinic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by_clinician_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    # The patient record created by the clinic, linked when consumed.
    patient_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=True, index=True
    )
    patient_name: Mapped[str] = mapped_column(String(200), nullable=False)
    patient_email: Mapped[str] = mapped_column(String(320), nullable=False)
    assigned_clinician_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    consumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
