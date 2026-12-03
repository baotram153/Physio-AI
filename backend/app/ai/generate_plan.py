"""Draft generation (plan §4 item 3).

patient profile + latest VERIFIED assessment + pathway/stage + previous
exercises + feedback + PUBLISHED catalogue (compact metadata) → structured
plan JSON. Server post-validates (plan §9 task 7 done-when):

- the required-information gate blocks generation until the clinician
  resolves the gaps (fill manually or mark explicitly-not-available);
- exercise IDs must exist and be PUBLISHED — anything else is rejected;
- dosage is clamped to the catalogue's prescription parameters with
  violations flagged for clinician review.

Mock mode resolves from the typed fixture (reconciled onto real PUBLISHED
exercises) after the deliberate delay. LLM output never becomes clinical
state directly: items land as a new PlanRevision + PlanItems on the DRAFT
plan — clinician approval gates all patient visibility.
"""

import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.config import mock_job_delay
from app.ai.fixtures import mock_plan_draft
from app.ai.jobs.plan_persistence import (
    active_restrictions,
    compact_catalogue,
    load_catalogue,
    load_current_items,
    plan_item_to_data,
    write_plan_revision,
)
from app.ai.mocks import reconcile_fixture_items
from app.ai.schemas import PlanDraft
from app.ai.validate import parse_with_retry
from app.models import Assessment, CarePlan, Feedback, PlanItem
from app.models.enums import AssessmentStatus, AuthorType
from app.services.plan.clamp import clamp_plan_items
from app.services.plan.diff import compute_plan_diff
from app.services.plan.items import PlanItemData
from app.services.plan.state_machine import can_transition, transition
from app.services.required_info import ensure_required_info

DraftCaller = Callable[[dict[str, object]], Awaitable[dict[str, Any]]]


async def latest_verified_assessment(
    session: AsyncSession, patient_id: uuid.UUID
) -> Assessment | None:
    return await session.scalar(
        select(Assessment)
        .where(
            Assessment.patient_id == patient_id,
            Assessment.status == AssessmentStatus.VERIFIED,
        )
        .order_by(desc(Assessment.created_at))
        .limit(1)
    )


def _soap_content(field: object) -> str:
    if isinstance(field, dict):
        content = field.get("content")
        if isinstance(content, str):
            return content
    return ""


def _assessment_context(assessment: Assessment) -> dict[str, object]:
    return {
        "soap": {
            "subjective": _soap_content(assessment.subjective),
            "objective": _soap_content(assessment.objective),
            "assessment": _soap_content(assessment.assessment),
            "plan": _soap_content(assessment.plan),
        },
        "restrictions": active_restrictions(assessment.restrictions),
        "pathway": dict(assessment.pathway_snapshot or {}),
        "stage": dict(assessment.stage_snapshot or {}),
    }


async def _previous_exercises(
    session: AsyncSession, patient_id: uuid.UUID
) -> list[dict[str, object]]:
    rows = await session.execute(
        select(PlanItem, CarePlan)
        .join(CarePlan, PlanItem.care_plan_id == CarePlan.id)
        .where(CarePlan.patient_id == patient_id)
        .order_by(desc(CarePlan.created_at))
        .limit(30)
    )
    return [
        {
            "exerciseName": _snapshot_name(item.exercise_snapshot),
            "dosage": dict(item.dosage),
        }
        for item, _plan in rows
    ]


def _snapshot_name(snapshot: object) -> object:
    if isinstance(snapshot, dict):
        return snapshot.get("name")
    return None


async def _recent_feedback(
    session: AsyncSession, patient_id: uuid.UUID
) -> list[dict[str, object]]:
    rows = await session.scalars(
        select(Feedback)
        .where(Feedback.patient_id == patient_id)
        .order_by(desc(Feedback.date))
        .limit(20)
    )
    return [
        {
            "completion": row.completion,
            "difficulty": row.difficulty,
            "barriers": [barrier.get("type") for barrier in row.barriers],
            "symptomResponse": row.symptom_response,
        }
        for row in rows
    ]


def _patient_context(patient: Any) -> dict[str, object]:
    return {
        "profile": dict(patient.profile),
        "history": dict(patient.history),
        "goals": dict(patient.goals),
        "practicalLimitations": dict(patient.practical_limitations),
        "previousExerciseHistory": dict(patient.previous_exercise_history),
        "timezone": patient.timezone,
    }


def _catalogue_context(published_rows: list[Any]) -> dict[str, object]:
    return compact_catalogue(published_rows)


async def run_plan_draft_job(
    session: AsyncSession,
    *,
    patient_id: uuid.UUID,
    care_plan_id: uuid.UUID,
    generate: DraftCaller | None,
) -> dict[str, object]:
    """Generate a plan draft. `generate=None` selects mock mode.

    Raises RequiredInfoMissingError when the gate blocks generation (the
    job wiring maps it to the REQUIRED_INFO_MISSING machine code). A plan
    that left the editable states while the job was queued (concurrent
    clinician approve/archive) is a no-op — stale LLM output must never
    overwrite clinical state (plan §2 rule 1)."""
    from app.models import Patient

    patient = await session.get(Patient, patient_id)
    care_plan = await session.get(CarePlan, care_plan_id)
    if patient is None or care_plan is None:
        return {"skipped": "patient_or_plan_not_found"}
    if not can_transition(care_plan.status, "GENERATE_DRAFT"):
        return {"skipped": "plan_not_editable"}

    assessment = await latest_verified_assessment(session, patient_id)
    ensure_required_info(
        patient_missing_fields=list(patient.missing_fields),
        has_verified_assessment=assessment is not None,
        pathway_id=assessment.pathway_id if assessment else None,
        stage_id=assessment.stage_id if assessment else None,
        restrictions=list(assessment.restrictions) if assessment else [],
        soap=(
            {
                "subjective": assessment.subjective,
                "objective": assessment.objective,
                "assessment": assessment.assessment,
                "plan": assessment.plan,
            }
            if assessment
            else {}
        ),
    )

    catalogue, exercises_by_id = await load_catalogue(session)
    published = [entry for entry in catalogue if entry.status.value == "PUBLISHED"]
    if not published:
        return {"needsManualInput": True, "reason": "no_published_exercises"}
    published_rows = [exercises_by_id[entry.exercise_id] for entry in published]

    payload: dict[str, object] = {
        "patient": _patient_context(patient),
        "assessment": _assessment_context(assessment) if assessment else {},
        "previousExercises": await _previous_exercises(session, patient_id),
        "feedback": await _recent_feedback(session, patient_id),
        "catalogue": _catalogue_context(published_rows),
    }

    if generate is None:
        await mock_job_delay()
        proposals = reconcile_fixture_items(
            mock_plan_draft().items, published
        )
        mock = True
    else:
        parsed = await parse_with_retry(lambda: generate(payload), PlanDraft)
        if parsed is None:
            return {"needsManualInput": True, "reason": "ai_output_invalid"}
        proposals = parsed.items
        mock = False

    # Re-check under a row lock now that the LLM call is done: the clinician
    # may have approved or archived the plan while it ran. Approve/save take
    # the same lock, so stale LLM output never lands on a plan that left the
    # editable states (plan §2 rule 1).
    await session.refresh(care_plan, with_for_update=True)
    if not can_transition(care_plan.status, "GENERATE_DRAFT"):
        return {"skipped": "plan_not_editable"}

    clamped = clamp_plan_items(proposals, catalogue)
    if not clamped.items:
        # Every proposal was rejected by post-validation.
        return {
            "needsManualInput": True,
            "reason": "no_valid_items",
            "violations": [v.model_dump(mode="json") for v in clamped.violations],
        }

    # Re-generation diffs against the plan's current items, not an empty set.
    current_rows = await load_current_items(session, care_plan_id)
    current = [row for row in (plan_item_to_data(r) for r in current_rows) if row]
    await write_plan_revision(
        session,
        care_plan_id=care_plan_id,
        items=clamped.items,
        exercises_by_id=exercises_by_id,
        author_type=AuthorType.AI,
        diff=compute_plan_diff(
            current,
            clamped.items,
            exercise_names={e.exercise_id: e.name for e in catalogue},
        ),
    )
    # A draft now awaits clinician review (plan §3.1 state machine — the
    # same pure module the API layer uses). The guard is belt-and-braces:
    # the early bail above already ensured the plan is editable.
    if can_transition(care_plan.status, "GENERATE_DRAFT"):
        care_plan.status = transition(care_plan.status, "GENERATE_DRAFT")
    # The optimistic-lock version bumps so a clinician holding a stale
    # snapshot (unsaved edits made while this job ran) is reloaded via the
    # 409 conflict instead of silently overwriting the AI result.
    care_plan.version += 1
    return {
        "mock": mock,
        "items": item_summaries(clamped.items, exercises_by_id),
        "violations": [v.model_dump(mode="json") for v in clamped.violations],
    }


def item_summaries(
    items: list[PlanItemData], exercises_by_id: dict[uuid.UUID, Any]
) -> list[dict[str, object]]:
    return [
        {
            "exerciseId": str(item.exercise_id),
            "exerciseName": (
                exercises_by_id[item.exercise_id].name
                if item.exercise_id in exercises_by_id
                else None
            ),
            "dosage": {
                "sets": item.dosage.sets,
                "reps": item.dosage.reps,
                "holdSeconds": item.dosage.hold_seconds,
                "restSeconds": item.dosage.rest_seconds,
                "sessionsPerDay": item.dosage.sessions_per_day,
            },
            "scheduleDays": list(item.schedule_days),
            "rationale": item.rationale,
            "cautions": list(item.cautions),
            "progressionNote": item.progression_note,
        }
        for item in items
    ]
