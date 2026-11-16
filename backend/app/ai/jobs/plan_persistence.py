"""Plan persistence shared by the AI draft and revision jobs (plan §3.1).

Snapshot-on-every-save: every persisted change to a live plan's items — AI
generation, AI revision, later the manual builder — writes a new `PlanRevision`
and then brings `PlanItem`s in line with it.

Superseded items are ARCHIVED (`is_active = false`), never deleted: Feedback
rows reference `plan_items.id` with ON DELETE CASCADE and feedback history
must survive plan revisions (plan §3). Items whose exercise stays in the plan
are updated in place, so their row identity — and every feedback reference —
survives dosage/schedule edits.

Takes an explicit AsyncSession (injected port — plan §10) plus the catalogue
rows needed for the exercise version snapshots.
"""

import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Exercise, PlanItem, PlanRevision
from app.models.enums import AuthorType
from app.services.plan.clamp import CatalogueExercise, PrescriptionParameters
from app.services.plan.diff import PlanDiff
from app.services.plan.items import PlanDosage, PlanItemData


def dosage_to_json(dosage: PlanDosage) -> dict[str, object]:
    """The PlanItem dosage JSONB shape: camelCase keys (plan §3)."""
    value: dict[str, object] = {
        "sets": dosage.sets,
        "reps": dosage.reps,
        "restSeconds": dosage.rest_seconds,
    }
    if dosage.hold_seconds is not None:
        value["holdSeconds"] = dosage.hold_seconds
    if dosage.sessions_per_day is not None:
        value["sessionsPerDay"] = dosage.sessions_per_day
    return value


def dosage_from_json(raw: object) -> PlanDosage | None:
    """Parse the PlanItem dosage JSONB back into the canonical model."""
    if not isinstance(raw, dict):
        return None
    try:
        return PlanDosage(
            sets=int(raw["sets"]),
            reps=int(raw["reps"]),
            rest_seconds=int(raw["restSeconds"]),
            hold_seconds=(
                int(raw["holdSeconds"]) if raw.get("holdSeconds") is not None else None
            ),
            sessions_per_day=(
                int(raw["sessionsPerDay"])
                if raw.get("sessionsPerDay") is not None
                else None
            ),
        )
    except (KeyError, TypeError, ValueError):
        return None


def plan_item_to_data(item: PlanItem) -> PlanItemData | None:
    """Convert a stored PlanItem into the canonical diff/clamp model."""
    dosage = dosage_from_json(item.dosage)
    rationale = (item.rationale or "").strip()
    if dosage is None or not rationale:
        return None
    return PlanItemData(
        exercise_id=item.exercise_id,
        dosage=dosage,
        schedule_days=list(item.schedule_days),
        rationale=rationale,
        cautions=[c.strip() for c in (item.cautions or "").split(",") if c.strip()],
        progression_note=item.progression_note,
    )


def active_restrictions(restrictions: Sequence[object]) -> list[dict[str, object]]:
    """The restrictions fed to prompts: the well-known `{"kind": "none"}`
    marker is a gate-side convention, not a real restriction — never send it
    to the model (it would read it as an actual limitation)."""
    return [
        item
        for item in restrictions
        if isinstance(item, dict) and item.get("kind") != "none"
    ]


def compact_catalogue(published_rows: Sequence[Exercise]) -> dict[str, object]:
    """The catalogue context for the real-mode prompts (plan §4 "compact
    metadata"): ids, regions, precautions, and the prescription bounds the
    model must stay within (the server clamps afterwards regardless)."""
    return {
        "publishedExercises": [
            {
                "id": str(row.id),
                "name": row.name,
                "category": row.category,
                "bodyRegions": list(row.body_regions),
                "precautions": list(row.precautions),
                "evidenceReferences": list(row.evidence_references or []),
                "prescription": {
                    "sets": [row.min_sets, row.max_sets],
                    "reps": [row.min_reps, row.max_reps],
                    "holdSeconds": (
                        [row.min_hold_seconds, row.max_hold_seconds]
                        if row.min_hold_seconds is not None
                        and row.max_hold_seconds is not None
                        else None
                    ),
                    "restSeconds": [row.min_rest_seconds, row.max_rest_seconds],
                },
            }
            for row in published_rows
        ]
    }


async def load_current_items(
    session: AsyncSession, care_plan_id: uuid.UUID
) -> list[PlanItem]:
    """The ACTIVE items of a plan, in order (archived rows excluded)."""
    return list(
        await session.scalars(
            select(PlanItem)
            .where(PlanItem.care_plan_id == care_plan_id, PlanItem.is_active.is_(True))
            .order_by(PlanItem.order)
        )
    )


def exercise_snapshot(exercise: Exercise) -> dict[str, object]:
    """The patient-card snapshot stored on each PlanItem so catalogue edits
    never mutate an existing plan (plan §3)."""
    return {
        "name": exercise.name,
        "category": exercise.category,
        "illustrationKey": exercise.illustration_key,
        "instructions": list(exercise.instructions),
        "precautions": list(exercise.precautions),
        "equipment": list(exercise.equipment),
        "version": exercise.version,
    }


async def write_plan_revision(
    session: AsyncSession,
    *,
    care_plan_id: uuid.UUID,
    items: Sequence[PlanItemData],
    exercises_by_id: Mapping[uuid.UUID, Exercise],
    author_type: AuthorType,
    author_user_id: uuid.UUID | None = None,
    clinician_prompt: str | None = None,
    diff: PlanDiff | None = None,
) -> PlanRevision:
    """Append one immutable PlanRevision and bring the PlanItems in line.

    Feedback-safe by construction: items whose exercise stays in the plan are
    updated in place (row identity survives); items dropping out of the plan
    are archived (`is_active = false`), never deleted — Feedback rows cascade
    on delete and must survive revisions (plan §3)."""
    next_number = (
        await session.scalar(
            select(func.max(PlanRevision.revision_number)).where(
                PlanRevision.care_plan_id == care_plan_id
            )
        )
        or 0
    ) + 1

    revision = PlanRevision(
        care_plan_id=care_plan_id,
        revision_number=next_number,
        author_type=author_type,
        author_user_id=author_user_id,
        clinician_prompt=clinician_prompt,
        snapshot=[item.model_dump(mode="json") for item in items],
        diff=diff.model_dump(mode="json") if diff is not None else None,
        created_at=datetime.now(UTC),
    )
    session.add(revision)

    existing_rows = await load_current_items(session, care_plan_id)
    existing_by_exercise = {row.exercise_id: row for row in existing_rows}
    new_exercise_ids = {item.exercise_id for item in items}

    # Archive items whose exercise dropped out of the plan (never delete).
    dropped = [
        row for row in existing_rows if row.exercise_id not in new_exercise_ids
    ]
    if dropped:
        await session.execute(
            update(PlanItem)
            .where(PlanItem.id.in_([row.id for row in dropped]))
            .values(is_active=False)
        )

    for order, item in enumerate(items):
        exercise = exercises_by_id.get(item.exercise_id)
        if exercise is None:
            # clamp_plan_items has already rejected unknown IDs; this is a
            # belt-and-braces guard for direct callers.
            raise ValueError(f"exercise {item.exercise_id} not provided")
        cautions = ", ".join(item.cautions) if item.cautions else None
        existing = existing_by_exercise.get(item.exercise_id)
        if existing is not None:
            # Update in place: keeps the row (and its feedback references)
            # stable across dosage/schedule edits.
            existing.exercise_version = exercise.version
            existing.exercise_snapshot = exercise_snapshot(exercise)
            existing.dosage = dosage_to_json(item.dosage)
            existing.schedule_days = list(item.schedule_days)
            existing.rationale = item.rationale
            existing.cautions = cautions
            existing.progression_note = item.progression_note
            existing.order = order
            existing.is_active = True
        else:
            session.add(
                PlanItem(
                    care_plan_id=care_plan_id,
                    exercise_id=item.exercise_id,
                    exercise_version=exercise.version,
                    exercise_snapshot=exercise_snapshot(exercise),
                    dosage=dosage_to_json(item.dosage),
                    schedule_days=list(item.schedule_days),
                    rationale=item.rationale,
                    cautions=cautions,
                    progression_note=item.progression_note,
                    order=order,
                    is_active=True,
                )
            )
    await session.flush()
    return revision


async def load_catalogue(
    session: AsyncSession,
) -> tuple[list[CatalogueExercise], dict[uuid.UUID, Exercise]]:
    """The full exercise catalogue: normalized clamp entries + ORM rows by
    id. Only PUBLISHED entries pass clamping, but the full catalogue is
    returned so unknown/draft IDs are reported precisely."""
    rows = list(await session.scalars(select(Exercise).order_by(Exercise.name)))
    catalogue = [
        CatalogueExercise(
            exercise_id=row.id,
            name=row.name,
            status=row.status,
            version=row.version,
            parameters=_parameters_from(row),
        )
        for row in rows
    ]
    return catalogue, {row.id: row for row in rows}


def _parameters_from(row: Exercise) -> PrescriptionParameters:
    # The catalogue carries no sessions-per-day bounds: proposals with that
    # field get it stripped (with a violation) rather than invented.
    return PrescriptionParameters(
        min_sets=row.min_sets,
        max_sets=row.max_sets,
        min_reps=row.min_reps,
        max_reps=row.max_reps,
        min_hold_seconds=row.min_hold_seconds,
        max_hold_seconds=row.max_hold_seconds,
        min_rest_seconds=row.min_rest_seconds,
        max_rest_seconds=row.max_rest_seconds,
        min_sessions_per_day=None,
        max_sessions_per_day=None,
    )
