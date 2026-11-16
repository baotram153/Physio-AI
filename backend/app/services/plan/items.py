"""Canonical plan-item shape (plan §3, §4).

Shared by AI drafts, AI revisions, and the (task 8) manual plan builder, so
dosage clamping and diff computation operate on one model regardless of the
author. Pure Pydantic — no ORM, no FastAPI, no AI-module imports.
"""

import uuid

from pydantic import BaseModel, Field, field_validator


class PlanDosage(BaseModel):
    sets: int = Field(ge=1, le=20)
    reps: int = Field(ge=0, le=100)
    hold_seconds: int | None = Field(default=None, ge=0, le=600)
    rest_seconds: int = Field(ge=0, le=600)
    sessions_per_day: int | None = Field(default=None, ge=1, le=4)


class PlanItemData(BaseModel):
    """One plan item independent of authorship: exercise ref + dosage +
    weekly schedule + clinician-facing prose."""

    exercise_id: uuid.UUID
    dosage: PlanDosage
    # Weekly model: which days (0=Monday … 6=Sunday) the item appears on.
    schedule_days: list[int]
    rationale: str = Field(min_length=1)
    cautions: list[str] = Field(default_factory=list)
    progression_note: str | None = None

    @field_validator("schedule_days")
    @classmethod
    def _valid_week_days(cls, value: list[int]) -> list[int]:
        if not value:
            raise ValueError("schedule_days must not be empty")
        if any(day < 0 or day > 6 for day in value):
            raise ValueError("schedule_days entries must be 0-6 (Monday-Sunday)")
        return value
