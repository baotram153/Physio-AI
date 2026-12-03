"""Feedback timeline + audit-log viewer routes (plan §6.2, §6.3, §9 task 8).

Both are read-only. The feedback timeline is clinic-scoped by patient; the
audit viewer additionally requires clinicians to scope their queries to one
of their own patients (admins may browse freely) — append-only rows are
never modified here, only filtered.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.scope import scoped_patient
from app.core.deps import require_role
from app.db.session import get_session
from app.models import AuditLog, Feedback, PlanItem, User
from app.models.enums import (
    SymptomDuration,
    SymptomOnset,
    SymptomResponse,
    UserRole,
    enum_or_none,
)
from app.schemas.timeline import AuditLogEntry, AuditLogPage, FeedbackEntry, FeedbackTimeline

_STAFF = (UserRole.ADMIN, UserRole.CLINICIAN)

feedback_router = APIRouter(
    prefix="/feedback",
    tags=["feedback"],
    dependencies=[Depends(require_role(*_STAFF))],
)
audit_router = APIRouter(
    prefix="/audit-logs",
    tags=["audit"],
    dependencies=[Depends(require_role(UserRole.ADMIN, UserRole.CLINICIAN))],
)


def _exercise_name(snapshot: object) -> str | None:
    if isinstance(snapshot, dict):
        name = snapshot.get("name")
        if isinstance(name, str):
            return name
    return None


@feedback_router.get("", response_model=FeedbackTimeline)
async def list_feedback(
    patient_id: uuid.UUID = Query(),
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> FeedbackTimeline:
    """The clinician's feedback timeline for one patient (plan §6.2)."""
    user = staff
    patient = await scoped_patient(session, user, patient_id)
    rows = await session.execute(
        select(Feedback, PlanItem.exercise_snapshot)
        .outerjoin(PlanItem, Feedback.plan_item_id == PlanItem.id)
        .where(Feedback.patient_id == patient.id)
        .order_by(Feedback.date.desc(), Feedback.created_at.desc())
        .limit(200)
    )
    return FeedbackTimeline(
        entries=[
            FeedbackEntry(
                id=feedback.id,
                plan_item_id=feedback.plan_item_id,
                patient_id=feedback.patient_id,
                date=feedback.date,
                completion=feedback.completion,
                sessions_done=feedback.sessions_done,
                sets_done=feedback.sets_done,
                reps_done=feedback.reps_done,
                difficulty=feedback.difficulty,
                symptom_response=enum_or_none(SymptomResponse, feedback.symptom_response),
                symptom_onset=enum_or_none(SymptomOnset, feedback.symptom_onset),
                symptom_duration=enum_or_none(SymptomDuration, feedback.symptom_duration),
                barriers=list(feedback.barriers),
                note=feedback.note,
                exercise_name=_exercise_name(snapshot),
                created_at=feedback.created_at,
            )
            for feedback, snapshot in rows
        ]
    )


@audit_router.get("", response_model=AuditLogPage)
async def list_audit_logs(
    patient_id: uuid.UUID | None = Query(default=None),
    action: str | None = Query(default=None, max_length=64),
    actor_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> AuditLogPage:
    """Read-only, filterable audit viewer (plan §6.2). Clinicians must scope
    their query to one of their own patients; admins may browse freely."""
    user = staff

    filters = []
    if patient_id is not None:
        # Clinician scope check: the patient must belong to their clinic.
        await scoped_patient(session, user, patient_id)
        patient_id_str = str(patient_id)
        # Rows related to the patient: direct patient targets plus events
        # whose payload attributes them to the patient (plans, assessments).
        filters.append(
            or_(
                AuditLog.target_id == patient_id_str,
                AuditLog.payload["patientId"].astext == patient_id_str,
            )
        )
    elif user.role is not UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Clinicians must scope audit queries to a patient",
        )

    if action is not None:
        filters.append(AuditLog.action == action)
    if actor_id is not None:
        filters.append(AuditLog.actor_id == actor_id)

    query = select(AuditLog)
    if filters:
        query = query.where(*filters)
    total = (
        await session.execute(
            select(func.count()).select_from(query.subquery())
        )
    ).scalar_one()
    rows = list(
        await session.scalars(
            query.order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)
        )
    )
    return AuditLogPage(
        entries=[
            AuditLogEntry(
                id=row.id,
                actor_id=row.actor_id,
                actor_role=row.actor_role,
                action=row.action,
                target_type=row.target_type,
                target_id=row.target_id,
                payload=dict(row.payload),
                created_at=row.created_at,
            )
            for row in rows
        ],
        total=total,
    )
