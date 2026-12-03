"""Pydantic v2 response model for the clinician dashboard (plan §6.2, §9 task 8).

One row per patient with everything the status chips need: onboarding state,
the latest assessment status, the live care plan status, and the
needs-review-by-date surfacing (plan §5: plans never auto-expire — the
dashboard flags them).
"""

import uuid
from datetime import date, datetime

from pydantic import BaseModel

from app.models.enums import AssessmentStatus, CarePlanStatus, OnboardingStatus


class PatientDashboardEntry(BaseModel):
    id: uuid.UUID
    clinic_id: uuid.UUID
    assigned_clinician_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    name: str | None = None
    email: str | None = None
    onboarding_status: OnboardingStatus
    missing_fields: list[str]
    timezone: str
    created_at: datetime

    latest_assessment_id: uuid.UUID | None = None
    latest_assessment_status: AssessmentStatus | None = None

    plan_id: uuid.UUID | None = None
    plan_status: CarePlanStatus | None = None
    review_date: date | None = None
    # APPROVED plan whose review date has passed (plan §6.2 dashboard).
    needs_review: bool = False
