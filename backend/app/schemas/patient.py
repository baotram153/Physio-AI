"""Pydantic v2 request/response models for patients + onboarding (plan §6.3)."""

import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

from app.models.enums import OnboardingStatus

# --- Wizard step payloads (plan §6.2 steps 3-6) -------------------------------


def _clean_strings(value: list[str]) -> list[str]:
    # Trim and drop empties so "saved but skipped" stays detectable.
    return [item.strip() for item in value if item.strip()]


StringList = Annotated[list[str], AfterValidator(_clean_strings)]


class ProfileStepRequest(BaseModel):
    """Step 3 — profile basics."""

    preferred_name: str | None = Field(default=None, max_length=200)
    date_of_birth: date | None = None
    timezone: str | None = Field(default=None, max_length=64)


class HistoryStepRequest(BaseModel):
    """Step 4 — medical history & practical limitations."""

    conditions: StringList = Field(default_factory=list, max_length=50)
    surgeries: StringList = Field(default_factory=list, max_length=50)
    medications: StringList = Field(default_factory=list, max_length=50)
    history_free_text: str = Field(default_factory=str, max_length=10000)
    limitation_items: StringList = Field(default_factory=list, max_length=50)
    limitations_free_text: str = Field(default_factory=str, max_length=10000)


class GoalsStepRequest(BaseModel):
    """Step 5 — goals (chips + free text)."""

    chips: StringList = Field(default_factory=list, max_length=30)
    free_text: str = Field(default_factory=str, max_length=10000)


class ExperienceStepRequest(BaseModel):
    """Step 6 — previous exercise experience."""

    experiences: StringList = Field(default_factory=list, max_length=50)
    free_text: str = Field(default_factory=str, max_length=10000)


STEP_REQUESTS: dict[str, type[BaseModel]] = {
    "profile": ProfileStepRequest,
    "history": HistoryStepRequest,
    "goals": GoalsStepRequest,
    "experience": ExperienceStepRequest,
}

# --- Responses -----------------------------------------------------------------


class OnboardingStepData(BaseModel):
    """The patient's own step payloads (canonical shapes) — prefills the
    resumable wizard."""

    profile: dict[str, object] = Field(default_factory=dict)
    history: dict[str, object] = Field(default_factory=dict)
    practical_limitations: dict[str, object] = Field(default_factory=dict)
    goals: dict[str, object] = Field(default_factory=dict)
    experience: dict[str, object] = Field(default_factory=dict)


class PatientOnboardingState(BaseModel):
    onboarding_status: OnboardingStatus
    # Every step visited + consent given: the patient app opens even when some
    # steps were skipped (those stay in `missing_fields`).
    wizard_completed: bool
    missing_fields: list[str]
    saved_steps: list[str]
    consent_accepted: bool
    resume_step: str
    steps: OnboardingStepData
    # IANA zone driving the Today view; the Profile tab edits it.
    timezone: str


class PatientSummary(BaseModel):
    """Clinician-facing list row (plan §6.2 dashboard patient list)."""

    id: uuid.UUID
    clinic_id: uuid.UUID
    assigned_clinician_id: uuid.UUID | None
    user_id: uuid.UUID | None
    name: str | None
    email: str | None
    onboarding_status: OnboardingStatus
    missing_fields: list[str]
    timezone: str
    created_at: datetime


class PatientDetail(PatientSummary):
    """Clinician-facing patient record — `missing_fields` is the
    clarification-request list (plan §9 task 5 done-when)."""

    profile: dict[str, object]
    history: dict[str, object]
    goals: dict[str, object]
    practical_limitations: dict[str, object]
    previous_exercise_history: dict[str, object]
