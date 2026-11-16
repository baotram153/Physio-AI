"""Dosage post-validation + clamping (plan §4, §9 task 7).

Pure function shared by draft generation, revision, and the manual plan
builder. AI-proposed items are untrusted: exercise IDs must exist in the
catalogue and be PUBLISHED (anything else is rejected and recorded as a
violation), and every dosage value is clamped into the catalogue's approved
prescription parameters with each clamp flagged for clinician review.
"""

import uuid
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel

from app.models.enums import ExerciseStatus
from app.services.plan.items import PlanDosage, PlanItemData

ViolationKind = Literal[
    "unknown_exercise", "unpublished_exercise", "duplicate_exercise", "dosage_clamped"
]


class PrescriptionParameters(BaseModel):
    """The clamping boundary — mirrors the Exercise catalogue columns."""

    min_sets: int
    max_sets: int
    min_reps: int
    max_reps: int
    min_hold_seconds: int | None = None
    max_hold_seconds: int | None = None
    min_rest_seconds: int
    max_rest_seconds: int
    min_sessions_per_day: int | None = None
    max_sessions_per_day: int | None = None


class CatalogueExercise(BaseModel):
    """Normalized catalogue entry — no ORM, so the function stays unit-testable."""

    exercise_id: uuid.UUID
    name: str
    status: ExerciseStatus
    version: int
    parameters: PrescriptionParameters


class ClampViolation(BaseModel):
    exercise_id: uuid.UUID
    kind: ViolationKind
    # Set for dosage clamps: the offending field and its proposed/clamped
    # values. `proposed`/`clamped` are None when hold/sessions are removed.
    field: str | None = None
    proposed: int | None = None
    clamped: int | None = None


class ClampResult(BaseModel):
    items: list[PlanItemData]
    violations: list[ClampViolation]


def _clamp_scalar(
    value: int, low: int, high: int
) -> int:
    return min(max(value, low), high)


def _clamp_dosage(
    dosage: PlanDosage, params: PrescriptionParameters, exercise_id: uuid.UUID
) -> tuple[PlanDosage, list[ClampViolation]]:
    violations: list[ClampViolation] = []

    def clamp(field: str, value: int, low: int, high: int) -> int:
        clamped = _clamp_scalar(value, low, high)
        if clamped != value:
            violations.append(
                ClampViolation(
                    exercise_id=exercise_id,
                    kind="dosage_clamped",
                    field=field,
                    proposed=value,
                    clamped=clamped,
                )
            )
        return clamped

    sets = clamp("sets", dosage.sets, params.min_sets, params.max_sets)
    reps = clamp("reps", dosage.reps, params.min_reps, params.max_reps)
    rest = clamp(
        "rest_seconds", dosage.rest_seconds, params.min_rest_seconds, params.max_rest_seconds
    )

    # Optional bounded fields: when the catalogue defines no range the value
    # is dropped to None (we never invent dosage data); when it defines one a
    # proposed None stays None for the clinician to fill.
    hold = dosage.hold_seconds
    if params.min_hold_seconds is None or params.max_hold_seconds is None:
        if hold is not None:
            violations.append(
                ClampViolation(
                    exercise_id=exercise_id,
                    kind="dosage_clamped",
                    field="hold_seconds",
                    proposed=hold,
                    clamped=None,
                )
            )
        hold = None
    elif hold is not None:
        hold = clamp("hold_seconds", hold, params.min_hold_seconds, params.max_hold_seconds)

    sessions = dosage.sessions_per_day
    if params.min_sessions_per_day is None or params.max_sessions_per_day is None:
        if sessions is not None:
            violations.append(
                ClampViolation(
                    exercise_id=exercise_id,
                    kind="dosage_clamped",
                    field="sessions_per_day",
                    proposed=sessions,
                    clamped=None,
                )
            )
        sessions = None
    elif sessions is not None:
        sessions = clamp(
            "sessions_per_day",
            sessions,
            params.min_sessions_per_day,
            params.max_sessions_per_day,
        )

    return (
        PlanDosage(
            sets=sets,
            reps=reps,
            hold_seconds=hold,
            rest_seconds=rest,
            sessions_per_day=sessions,
        ),
        violations,
    )


def clamp_plan_items(
    proposals: Sequence[PlanItemData], catalogue: Sequence[CatalogueExercise]
) -> ClampResult:
    """Post-validate and clamp proposed items against the catalogue.

    - Unknown or non-PUBLISHED exercise IDs are rejected (dropped) with a
      violation; only PUBLISHED exercises may enter a plan (plan §5).
    - Duplicate exercise IDs are rejected (first occurrence wins) — a plan
      must not contain the same exercise twice: the diff is keyed by
      exercise ID.
    - Dosage values are clamped into the catalogue's prescription parameters,
      each clamp recorded as a violation for clinician review.
    """
    catalogue_by_id = {entry.exercise_id: entry for entry in catalogue}
    items: list[PlanItemData] = []
    violations: list[ClampViolation] = []
    seen_exercises: set[uuid.UUID] = set()

    for proposal in proposals:
        if proposal.exercise_id in seen_exercises:
            violations.append(
                ClampViolation(
                    exercise_id=proposal.exercise_id, kind="duplicate_exercise"
                )
            )
            continue
        seen_exercises.add(proposal.exercise_id)

        entry = catalogue_by_id.get(proposal.exercise_id)
        if entry is None:
            violations.append(
                ClampViolation(
                    exercise_id=proposal.exercise_id, kind="unknown_exercise"
                )
            )
            continue
        if entry.status is not ExerciseStatus.PUBLISHED:
            violations.append(
                ClampViolation(
                    exercise_id=proposal.exercise_id, kind="unpublished_exercise"
                )
            )
            continue

        clamped_dosage, dosage_violations = _clamp_dosage(
            proposal.dosage, entry.parameters, proposal.exercise_id
        )
        violations.extend(dosage_violations)
        items.append(
            PlanItemData(
                exercise_id=proposal.exercise_id,
                dosage=clamped_dosage,
                schedule_days=list(proposal.schedule_days),
                rationale=proposal.rationale,
                cautions=list(proposal.cautions),
                progression_note=proposal.progression_note,
            )
        )

    return ClampResult(items=items, violations=violations)
