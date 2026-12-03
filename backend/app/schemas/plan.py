"""Pydantic v2 request/response models for care plans (plan §6.3, §9 task 8)."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.enums import AuthorType, CarePlanStatus
from app.services.plan.clamp import ClampViolation
from app.services.plan.diff import PlanDiff
from app.services.plan.items import PlanDosage

# --- Requests ------------------------------------------------------------------


class PlanCreateRequest(BaseModel):
    patient_id: uuid.UUID


class PlanItemInput(BaseModel):
    """One item in the manual builder / inline editor payload. Dosage is
    clamped to the catalogue's prescription parameters server-side."""

    exercise_id: uuid.UUID
    dosage: PlanDosage
    schedule_days: list[int]
    rationale: str = Field(min_length=1, max_length=2000)
    cautions: list[str] = Field(default_factory=list, max_length=20)
    progression_note: str | None = Field(default=None, max_length=2000)


class PlanItemsUpdateRequest(BaseModel):
    """Optimistic-locked item save: `expected_version` must match the
    CarePlan's current version or the save is rejected with 409 (plan §3.1)."""

    expected_version: int = Field(ge=1)
    items: list[PlanItemInput] = Field(max_length=50)


class PlanRevisionRequest(BaseModel):
    """Alternative flow 6: the clinician's natural-language instruction."""

    prompt: str = Field(min_length=1, max_length=4000)


class PlanApprovalRequest(BaseModel):
    expected_version: int = Field(ge=1)
    # Defaults to +4 weeks when omitted (plan §6.2 approval sheet).
    review_date: date | None = None


# --- Responses -----------------------------------------------------------------


class PlanItemOut(BaseModel):
    id: uuid.UUID
    exercise_id: uuid.UUID
    # Snapshot display fields — catalogue edits never mutate these.
    exercise_name: str
    exercise_snapshot: dict[str, object]
    dosage: dict[str, object]
    schedule_days: list[int]
    rationale: str | None = None
    cautions: str | None = None
    progression_note: str | None = None
    order: int


class PlanRevisionOut(BaseModel):
    id: uuid.UUID
    revision_number: int
    author_type: AuthorType
    clinician_prompt: str | None = None
    diff: PlanDiff | None = None
    item_count: int
    created_at: datetime


class PlanApprovalOut(BaseModel):
    approved_by: uuid.UUID
    approved_at: datetime
    snapshot_revision_id: uuid.UUID | None = None


class CarePlanSummary(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    clinician_id: uuid.UUID
    status: CarePlanStatus
    review_date: date | None = None
    version: int
    created_at: datetime
    updated_at: datetime


class CarePlanDetail(CarePlanSummary):
    """Everything the plan-review page renders: active items, the full
    revision history, the approval record, and the cumulative diff
    (revision #1 → current items — the net effect of the whole
    request-changes conversation, plan §3)."""

    items: list[PlanItemOut]
    revisions: list[PlanRevisionOut]
    latest_approval: PlanApprovalOut | None = None
    cumulative_diff: PlanDiff | None = None
    # The required-information gate, computed server-side from the same
    # backend constant the draft job enforces (plan §4).
    required_missing: list[str]
    # True when an AI draft/revision job for this plan ran in mock mode, so
    # the "mock mode" badge persists after the job finishes (plan §4).
    mock_mode: bool = False


class PlanSaveResponse(CarePlanDetail):
    """Manual-builder/inline-edit save result: the updated plan plus the
    clamp violations the clinician should review (plan §4)."""

    violations: list[ClampViolation]
