"""Catalogue + taxonomy read routes for the clinician app (plan §6.3, §9 task 8).

The exercise picker only ever sees PUBLISHED entries — draft and archived
exercises cannot enter a plan (plan §5). Taxonomy edits are task 10's admin
surface; assessments hold their own snapshots so nothing here mutates
history (plan §3).
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_role
from app.db.session import get_session
from app.models import Exercise, Pathway, Stage, User
from app.models.enums import ExerciseStatus, TaxonomyStatus, UserRole
from app.schemas.catalogue import (
    ExercisePublic,
    PathwayPublic,
    PrescriptionPublic,
    StagePublic,
)

_STAFF = (UserRole.ADMIN, UserRole.CLINICIAN, UserRole.CONTENT_REVIEWER)

exercises_router = APIRouter(
    prefix="/exercises",
    tags=["catalogue"],
    dependencies=[Depends(require_role(*_STAFF))],
)
pathways_router = APIRouter(
    prefix="/pathways",
    tags=["catalogue"],
    dependencies=[Depends(require_role(*_STAFF))],
)


def _prescription(row: Exercise) -> PrescriptionPublic:
    return PrescriptionPublic(
        min_sets=row.min_sets,
        max_sets=row.max_sets,
        min_reps=row.min_reps,
        max_reps=row.max_reps,
        min_hold_seconds=row.min_hold_seconds,
        max_hold_seconds=row.max_hold_seconds,
        min_rest_seconds=row.min_rest_seconds,
        max_rest_seconds=row.max_rest_seconds,
    )


@exercises_router.get("", response_model=list[ExercisePublic])
async def list_exercises(
    _staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> list[ExercisePublic]:
    rows = await session.scalars(
        select(Exercise)
        .where(Exercise.status == ExerciseStatus.PUBLISHED)
        .order_by(Exercise.name)
    )
    return [
        ExercisePublic(
            id=row.id,
            name=row.name,
            category=row.category,
            description=row.description,
            body_regions=list(row.body_regions),
            instructions=list(row.instructions),
            illustration_key=row.illustration_key,
            equipment=list(row.equipment),
            precautions=list(row.precautions),
            evidence_references=list(row.evidence_references),
            status=row.status,
            version=row.version,
            prescription=_prescription(row),
        )
        for row in rows
    ]


@pathways_router.get("", response_model=list[PathwayPublic])
async def list_pathways(
    _staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> list[PathwayPublic]:
    pathways = list(
        await session.scalars(
            select(Pathway)
            .where(Pathway.status == TaxonomyStatus.PUBLISHED)
            .order_by(Pathway.name)
        )
    )
    stages = list(
        await session.scalars(
            select(Stage)
            .where(Stage.status == TaxonomyStatus.PUBLISHED)
            .order_by(Stage.pathway_id, Stage.order)
        )
    )
    by_pathway: dict[object, list[StagePublic]] = {}
    for stage in stages:
        by_pathway.setdefault(stage.pathway_id, []).append(
            StagePublic(
                id=stage.id,
                pathway_id=stage.pathway_id,
                order=stage.order,
                name=stage.name,
                milestone_description=stage.milestone_description,
                status=stage.status,
            )
        )
    return [
        PathwayPublic(
            id=pathway.id,
            name=pathway.name,
            body_region=pathway.body_region,
            description=pathway.description,
            status=pathway.status,
            stages=by_pathway.get(pathway.id, []),
        )
        for pathway in pathways
    ]
