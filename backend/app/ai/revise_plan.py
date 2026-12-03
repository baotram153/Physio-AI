"""Plan revision (plan §4 item 4, alternative flow 6).

Current draft + clinician natural-language instruction + patient
restrictions → revised plan. The structured diff is computed SERVER-SIDE by
the pure `app/services/plan/diff` service and stored on the new
PlanRevision — never by the LLM. Mock mode resolves from the typed fixture
(reconciled onto real PUBLISHED exercises) after the deliberate delay.
"""

import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.config import mock_job_delay
from app.ai.fixtures import mock_plan_revision
from app.ai.generate_plan import (
    item_summaries,
    latest_verified_assessment,
)
from app.ai.jobs.plan_persistence import (
    active_restrictions,
    compact_catalogue,
    load_catalogue,
    load_current_items,
    plan_item_to_data,
    write_plan_revision,
)
from app.ai.mocks import reconcile_fixture_items
from app.ai.schemas import PlanRevision as PlanRevisionOutput
from app.ai.validate import parse_with_retry
from app.models import CarePlan
from app.models.enums import AuthorType
from app.services.plan.clamp import clamp_plan_items
from app.services.plan.diff import compute_plan_diff
from app.services.plan.state_machine import can_transition, transition

RevisionCaller = Callable[[dict[str, object]], Awaitable[dict[str, Any]]]


async def run_plan_revision_job(
    session: AsyncSession,
    *,
    care_plan_id: uuid.UUID,
    clinician_prompt: str,
    revise: RevisionCaller | None,
) -> dict[str, object]:
    """Revise a draft plan per the clinician's instruction.
    `revise=None` selects mock mode."""
    care_plan = await session.get(CarePlan, care_plan_id)
    if care_plan is None:
        return {"skipped": "plan_not_found"}
    # A plan that left the revision loop while the job was queued (a
    # concurrent clinician approve/archive) is a no-op — stale LLM output
    # must never overwrite clinical state (plan §2 rule 1).
    if not can_transition(care_plan.status, "REVISION_APPLIED"):
        return {"skipped": "plan_not_editable"}

    # The patient's restrictions come from the latest VERIFIED assessment —
    # the same source draft generation uses (plan §4 item 4).
    assessment = await latest_verified_assessment(session, care_plan.patient_id)
    restrictions = (
        active_restrictions(assessment.restrictions) if assessment else []
    )

    item_rows = await load_current_items(session, care_plan_id)
    current = [row for row in (plan_item_to_data(item) for item in item_rows) if row]
    catalogue, exercises_by_id = await load_catalogue(session)
    published = [entry for entry in catalogue if entry.status.value == "PUBLISHED"]
    if not published:
        return {"needsManualInput": True, "reason": "no_published_exercises"}
    published_rows = [exercises_by_id[entry.exercise_id] for entry in published]

    if revise is None:
        await mock_job_delay()
        proposals = reconcile_fixture_items(mock_plan_revision().items, published)
        mock = True
    else:
        payload: dict[str, object] = {
            "clinicianInstruction": clinician_prompt,
            "restrictions": restrictions,
            # Each entry pairs one PlanItem row with its parsed model (or
            # falls back to the raw row) — never zip two independently
            # filtered lists.
            "currentPlan": [
                {
                    "exerciseId": str(row.exercise_id),
                    "exerciseName": (
                        row.exercise_snapshot.get("name")
                        if isinstance(row.exercise_snapshot, dict)
                        else None
                    ),
                    "dosage": dict(row.dosage),
                    "scheduleDays": list(row.schedule_days),
                    "rationale": row.rationale or "",
                }
                for row in item_rows
            ],
            "catalogue": compact_catalogue(published_rows),
        }
        parsed = await parse_with_retry(lambda: revise(payload), PlanRevisionOutput)
        if parsed is None:
            return {"needsManualInput": True, "reason": "ai_output_invalid"}
        proposals = parsed.items
        mock = False

    # Re-check under a row lock now that the (possibly minutes-long) LLM call
    # is done: the clinician may have approved or archived the plan while it
    # ran. Approve/save take the same lock, so the two writes serialise and
    # stale LLM output never lands on a plan that left the revision loop
    # (plan §2 rule 1).
    await session.refresh(care_plan, with_for_update=True)
    if not can_transition(care_plan.status, "REVISION_APPLIED"):
        return {"skipped": "plan_not_editable"}

    clamped = clamp_plan_items(proposals, catalogue)
    if not clamped.items:
        return {
            "needsManualInput": True,
            "reason": "no_valid_items",
            "violations": [v.model_dump(mode="json") for v in clamped.violations],
        }

    diff = compute_plan_diff(
        current,
        clamped.items,
        exercise_names={e.exercise_id: e.name for e in catalogue},
    )
    await write_plan_revision(
        session,
        care_plan_id=care_plan_id,
        items=clamped.items,
        exercises_by_id=exercises_by_id,
        author_type=AuthorType.AI,
        clinician_prompt=clinician_prompt,
        diff=diff,
    )
    # CHANGES_REQUESTED → PENDING_REVIEW once the revision lands (plan §3.1
    # state machine; belt-and-braces — the early bail ensured editability).
    if can_transition(care_plan.status, "REVISION_APPLIED"):
        care_plan.status = transition(care_plan.status, "REVISION_APPLIED")
    # Bump the optimistic-lock version: a clinician holding a stale snapshot
    # must hit the 409 reload prompt rather than overwrite this revision.
    care_plan.version += 1
    return {
        "mock": mock,
        "items": item_summaries(clamped.items, exercises_by_id),
        "diff": diff.model_dump(mode="json"),
        "violations": [v.model_dump(mode="json") for v in clamped.violations],
    }
