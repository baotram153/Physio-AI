"""Pydantic v2 request/response models for the patient app (plan §6.2,
§6.3, §9 task 9): Today view, Plan tab, exercise player, feedback logging and
History.

Patients only ever see an APPROVED (or PAUSED, previously approved) plan —
the clinician approval gate (AGENTS.md) — so these models carry the
patient-facing snapshot fields only, never draft/revision data.
"""

import uuid
from datetime import date, datetime
from typing import Self

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.enums import (
    CarePlanStatus,
    FeedbackBarrierType,
    FeedbackCompletion,
    IllustrationKey,
    SymptomDuration,
    SymptomOnset,
    SymptomResponse,
)
from app.services.plan.items import PlanDosage

# --- Plan ----------------------------------------------------------------------


class PatientExercise(BaseModel):
    """The exercise as it was when the plan was approved (the PlanItem's
    version snapshot — catalogue edits never mutate a live plan)."""

    name: str
    category: str | None = None
    illustration_key: IllustrationKey | None = None
    instructions: list[str]
    precautions: list[str]
    equipment: list[str]


class PatientPlanItem(BaseModel):
    id: uuid.UUID
    exercise: PatientExercise
    # None only for a corrupt stored dosage — the UI then shows no dosage line.
    dosage: PlanDosage | None = None
    schedule_days: list[int]
    rationale: str | None = None
    cautions: str | None = None
    order: int


class PatientPlanSummary(BaseModel):
    id: uuid.UUID
    # APPROVED or PAUSED only — nothing unapproved ever reaches a patient.
    status: CarePlanStatus
    review_date: date | None = None
    approved_at: datetime | None = None
    approved_by_name: str | None = None


class PatientPlanView(BaseModel):
    """The Plan tab: the full approved plan (the UI groups it by weekday)."""

    today: date
    timezone: str
    plan: PatientPlanSummary | None = None
    review_due: bool
    items: list[PatientPlanItem]


# --- Feedback ------------------------------------------------------------------


class FeedbackBarrier(BaseModel):
    type: FeedbackBarrierType
    note: str | None = Field(default=None, max_length=500)


class PatientFeedbackOut(BaseModel):
    id: uuid.UUID
    plan_item_id: uuid.UUID
    date: date
    completion: FeedbackCompletion
    sessions_done: int | None = None
    sets_done: int | None = None
    reps_done: int | None = None
    difficulty: int | None = None
    symptom_response: SymptomResponse | None = None
    symptom_onset: SymptomOnset | None = None
    symptom_duration: SymptomDuration | None = None
    barriers: list[FeedbackBarrier]
    note: str | None = None
    exercise_name: str | None = None
    created_at: datetime
    updated_at: datetime


class FeedbackLogRequest(BaseModel):
    """One session log from the feedback sheet. There is deliberately no
    `date`: the server computes the patient-local day (plan §3)."""

    completion: FeedbackCompletion
    # A log replayed from the offline queue carries the patient-local day it
    # was saved on. The server never uses it as the log date — it only
    # refuses (409 day_changed) when it differs from the server's own day,
    # so yesterday's session can't be recorded as today's.
    expected_date: date | None = None
    # Sessions done today, for items prescribed more than once a day.
    sessions_done: int | None = Field(default=None, ge=1, le=4)
    sets_done: int | None = Field(default=None, ge=0, le=20)
    reps_done: int | None = Field(default=None, ge=0, le=100)
    difficulty: int | None = Field(default=None, ge=1, le=5)
    symptom_response: SymptomResponse | None = None
    symptom_onset: SymptomOnset | None = None
    symptom_duration: SymptomDuration | None = None
    barriers: list[FeedbackBarrier] = Field(default_factory=list, max_length=5)
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("barriers")
    @classmethod
    def _unique_barrier_types(cls, value: list[FeedbackBarrier]) -> list[FeedbackBarrier]:
        types = [barrier.type for barrier in value]
        if len(types) != len(set(types)):
            raise ValueError("each barrier type may be given once")
        return value

    @field_validator("note")
    @classmethod
    def _blank_note_is_absent(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return value.strip()

    @model_validator(mode="after")
    def _normalize(self) -> Self:
        # A skipped session has no sets/reps/difficulty to report.
        if self.completion is FeedbackCompletion.SKIPPED:
            self.sessions_done = None
            self.sets_done = None
            self.reps_done = None
            self.difficulty = None
        # Timing only describes symptoms that actually occurred.
        if self.symptom_response in (None, SymptomResponse.NONE):
            self.symptom_onset = None
            self.symptom_duration = None
        return self


# --- Today ---------------------------------------------------------------------


class TodayItem(BaseModel):
    item: PatientPlanItem
    feedback: PatientFeedbackOut | None = None


class TodayView(BaseModel):
    """The Today view (plan §6.2). `date`/`weekday` are the patient-local
    day computed server-side; `items` are the exercises scheduled on it."""

    date: date
    weekday: int = Field(ge=0, le=6)
    timezone: str
    plan: PatientPlanSummary | None = None
    review_due: bool
    # False when there is no plan or it is PAUSED (logging disabled, plan §5).
    can_log: bool
    items: list[TodayItem]
    completed_count: int
    total_count: int


# --- History -------------------------------------------------------------------


class HistoryDay(BaseModel):
    """One cell of the History heat-strip (patient-local day)."""

    date: date
    full: int
    partial: int
    skipped: int


class PatientHistory(BaseModel):
    today: date
    timezone: str
    days: list[HistoryDay]
    entries: list[PatientFeedbackOut] = Field(max_length=200)
