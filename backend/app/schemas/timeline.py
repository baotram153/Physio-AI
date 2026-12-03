"""Pydantic v2 response models for the audit-log viewer and the feedback
timeline (plan §6.2, §6.3, §9 task 8)."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.enums import (
    FeedbackCompletion,
    SymptomDuration,
    SymptomOnset,
    SymptomResponse,
)


class AuditLogEntry(BaseModel):
    """Read-only audit viewer row. Payloads carry IDs and counts only —
    never content (no PHI, plan §3)."""

    id: uuid.UUID
    actor_id: uuid.UUID | None = None
    actor_role: str | None = None
    action: str
    target_type: str | None = None
    target_id: str | None = None
    payload: dict[str, object]
    created_at: datetime


class AuditLogPage(BaseModel):
    entries: list[AuditLogEntry]
    total: int


class FeedbackEntry(BaseModel):
    """One logged feedback row for the clinician's feedback timeline
    (plan §6.2 patient detail)."""

    id: uuid.UUID
    plan_item_id: uuid.UUID
    patient_id: uuid.UUID
    date: date
    completion: FeedbackCompletion
    sessions_done: int | None = None
    sets_done: int | None = None
    reps_done: int | None = None
    difficulty: int | None = None
    symptom_response: SymptomResponse | None = None
    symptom_onset: SymptomOnset | None = None
    symptom_duration: SymptomDuration | None = None
    barriers: list[dict[str, object]]
    note: str | None = None
    exercise_name: str | None = None
    created_at: datetime


class FeedbackTimeline(BaseModel):
    entries: list[FeedbackEntry] = Field(max_length=200)
