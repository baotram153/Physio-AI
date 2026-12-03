"""Pydantic v2 response models for the exercise catalogue + taxonomy
read paths the clinician app uses (plan §6.3, §9 task 8)."""

import uuid

from pydantic import BaseModel

from app.models.enums import ExerciseStatus, TaxonomyStatus


class PrescriptionPublic(BaseModel):
    """The clamping boundary — steppers in the plan editor are bounded by
    these values."""

    min_sets: int
    max_sets: int
    min_reps: int
    max_reps: int
    min_hold_seconds: int | None = None
    max_hold_seconds: int | None = None
    min_rest_seconds: int
    max_rest_seconds: int


class ExercisePublic(BaseModel):
    """A catalogue entry for the exercise picker (PUBLISHED only — draft and
    archived exercises never enter a plan, plan §5)."""

    id: uuid.UUID
    name: str
    category: str
    description: str | None = None
    body_regions: list[str]
    instructions: list[str]
    illustration_key: str
    equipment: list[str]
    precautions: list[str]
    evidence_references: list[str]
    status: ExerciseStatus
    version: int
    prescription: PrescriptionPublic


class StagePublic(BaseModel):
    id: uuid.UUID
    pathway_id: uuid.UUID
    order: int
    name: str
    milestone_description: str | None = None
    status: TaxonomyStatus


class PathwayPublic(BaseModel):
    """A pathway with its ordered stages — the SOAP editor's taxonomy
    selectors. Assessment rows keep their own snapshots, so taxonomy edits
    never mutate history (plan §3)."""

    id: uuid.UUID
    name: str
    body_region: str
    description: str | None = None
    status: TaxonomyStatus
    stages: list[StagePublic]
