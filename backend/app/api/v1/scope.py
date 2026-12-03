"""Clinic-scoping helpers shared by the clinician-app routers (plan §7).

Patients, assessments and care plans are only reachable through these
fetchers: every staff fetcher re-checks the caller's clinic membership and
returns a flat 403 on mismatch, and `own_patient` pins a PATIENT caller to
their own record (RBAC defense in depth — the authoritative check lives
in the endpoint, never in the frontend).
"""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import caller_clinic_ids
from app.models import Assessment, CarePlan, Patient, User
from app.models.enums import CarePlanStatus


async def scoped_patient(
    session: AsyncSession, user: User, patient_id: uuid.UUID
) -> Patient:
    patient = await session.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    if patient.clinic_id not in await caller_clinic_ids(session, user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    return patient


async def own_patient(session: AsyncSession, user: User) -> Patient:
    """The signed-in patient's own record — the only patient a PATIENT
    caller can ever reach (plan §7: patients see only their own data)."""
    patient = await session.scalar(select(Patient).where(Patient.user_id == user.id))
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No patient record")
    return patient


async def scoped_assessment(
    session: AsyncSession, user: User, assessment_id: uuid.UUID
) -> tuple[Assessment, Patient]:
    assessment = await session.get(Assessment, assessment_id)
    if assessment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found"
        )
    return assessment, await scoped_patient(session, user, assessment.patient_id)


async def scoped_care_plan(
    session: AsyncSession,
    user: User,
    care_plan_id: uuid.UUID,
    *,
    for_update: bool = False,
) -> tuple[CarePlan, Patient]:
    """`for_update=True` re-reads the plan under a row lock (after the scope
    check) for mutating endpoints: their version/status checks then serialise
    with the AI draft/revision jobs, which take the same lock before writing."""
    care_plan = await session.get(CarePlan, care_plan_id)
    if care_plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Care plan not found"
        )
    patient = await scoped_patient(session, user, care_plan.patient_id)
    if for_update:
        await session.refresh(care_plan, with_for_update=True)
    return care_plan, patient


async def live_plan_for_patient(
    session: AsyncSession, patient_id: uuid.UUID
) -> CarePlan | None:
    """The patient's single live (non-ARCHIVED) plan, if any."""
    return await session.scalar(
        select(CarePlan)
        .where(
            CarePlan.patient_id == patient_id,
            CarePlan.status != CarePlanStatus.ARCHIVED,
        )
        .order_by(CarePlan.created_at.desc())
    )
