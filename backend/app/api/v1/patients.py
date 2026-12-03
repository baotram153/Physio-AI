"""Patient routes (plan §6.3, §9 task 5).

Two routers in this module:

- `patient_router` — the signed-in patient's own onboarding endpoints
  (`/patients/me/onboarding`). Role-gated at BOTH the router and each
  endpoint (defense in depth). Resumable: GET returns the saved step
  payloads + resume position; PUT saves one step, recomputes
  `missing_fields`, and advances `onboarding_status`.
- `manage_router` — clinician/admin views of patients within their clinic
  (list + detail). The detail response carries `missing_fields`, the
  clarification-request list surfaced on the clinician's patient record.
"""

import uuid
from datetime import UTC, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.scope import own_patient
from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.deps import caller_clinic_ids, require_role
from app.db.session import get_session
from app.models import (
    Assessment,
    CarePlan,
    ConsentRecord,
    Patient,
    PatientInvitation,
    User,
)
from app.models.enums import CarePlanStatus, UserRole
from app.schemas.dashboard import PatientDashboardEntry
from app.schemas.patient import (
    ExperienceStepRequest,
    GoalsStepRequest,
    HistoryStepRequest,
    OnboardingStepData,
    PatientDetail,
    PatientOnboardingState,
    PatientSummary,
    ProfileStepRequest,
)
from app.services.onboarding import (
    PatientSnapshot,
    compute_missing_fields,
    compute_onboarding_status,
    merge_step,
    next_unsaved_step,
    wizard_finished,
)

patient_router = APIRouter(
    prefix="/patients/me/onboarding",
    tags=["patients"],
    dependencies=[Depends(require_role(UserRole.PATIENT))],
)
manage_router = APIRouter(
    prefix="/patients",
    tags=["patients"],
    dependencies=[Depends(require_role(UserRole.ADMIN, UserRole.CLINICIAN))],
)

_PATIENT_MANAGERS = (UserRole.ADMIN, UserRole.CLINICIAN)


def _snapshot(patient: Patient) -> PatientSnapshot:
    return PatientSnapshot(
        profile=dict(patient.profile),
        history=dict(patient.history),
        goals=dict(patient.goals),
        practical_limitations=dict(patient.practical_limitations),
        previous_exercise_history=dict(patient.previous_exercise_history),
    )


def _saved_steps(patient: Patient) -> list[str]:
    state = patient.onboarding_state
    value = state.get("savedSteps", []) if isinstance(state, dict) else []
    if not isinstance(value, list):
        return []
    return [step for step in value if isinstance(step, str)]


def _onboarding_state(
    patient: Patient, consent_accepted: bool
) -> PatientOnboardingState:
    saved_steps = _saved_steps(patient)
    missing = compute_missing_fields(
        saved_steps=saved_steps, snapshot=_snapshot(patient)
    )
    return PatientOnboardingState(
        onboarding_status=compute_onboarding_status(
            missing_fields=missing, consent_accepted=consent_accepted
        ),
        wizard_completed=wizard_finished(saved_steps, consent_accepted),
        missing_fields=missing,
        saved_steps=saved_steps,
        consent_accepted=consent_accepted,
        resume_step=next_unsaved_step(saved_steps, consent_accepted),
        steps=OnboardingStepData(
            profile=dict(patient.profile),
            history=dict(patient.history),
            practical_limitations=dict(patient.practical_limitations),
            goals=dict(patient.goals),
            experience=dict(patient.previous_exercise_history),
        ),
        timezone=patient.timezone,
    )


async def _consent_accepted(session: AsyncSession, user: User) -> bool:
    record = await session.scalar(
        select(ConsentRecord.id).where(ConsentRecord.user_id == user.id).limit(1)
    )
    return record is not None


async def _save_step(
    *,
    request: Request,
    user: User,
    session: AsyncSession,
    step: str,
    persist: dict[str, dict[str, object]],
    timezone: str | None = None,
) -> PatientOnboardingState:
    patient = await own_patient(session, user)
    previous_timezone = patient.timezone
    if timezone is not None:
        try:
            ZoneInfo(timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Unknown timezone",
            ) from exc
        patient.timezone = timezone

    for attr, incoming in persist.items():
        current = getattr(patient, attr)
        setattr(patient, attr, merge_step(current, dict(incoming)))

    saved_steps = _saved_steps(patient)
    if step not in saved_steps:
        saved_steps.append(step)
    patient.onboarding_state = {"savedSteps": saved_steps}

    consent = await _consent_accepted(session, user)
    missing = compute_missing_fields(
        saved_steps=saved_steps, snapshot=_snapshot(patient)
    )
    patient.onboarding_status = compute_onboarding_status(
        missing_fields=missing, consent_accepted=consent
    )
    patient.missing_fields = missing

    await record_audit(
        session,
        action="SAVE_ONBOARDING_STEP",
        actor_id=user.id,
        actor_role=user.role,
        target_type="patient",
        target_id=patient.id,
        # The zone moves the patient's server-computed "today" (and so their
        # feedback dates): record that it changed, but not the zone itself.
        payload={"step": step, "timezoneChanged": patient.timezone != previous_timezone},
        request=request,
        salt=get_settings().session_secret,
    )
    await session.flush()
    return _onboarding_state(patient, consent)


@patient_router.get("", response_model=PatientOnboardingState)
async def get_my_onboarding(
    user: User = Depends(require_role(UserRole.PATIENT)),
    session: AsyncSession = Depends(get_session),
) -> PatientOnboardingState:
    patient = await own_patient(session, user)
    return _onboarding_state(patient, await _consent_accepted(session, user))


@patient_router.put("/profile", response_model=PatientOnboardingState)
async def save_profile_step(
    payload: ProfileStepRequest,
    request: Request,
    user: User = Depends(require_role(UserRole.PATIENT)),
    session: AsyncSession = Depends(get_session),
) -> PatientOnboardingState:
    # A field that is sent replaces the stored value — sending it empty clears
    # it (the Profile tab); a field that is omitted is left alone (the
    # wizard's "Skip for now" sends no fields at all).
    incoming: dict[str, object] = {}
    sent = payload.model_fields_set
    if "preferred_name" in sent:
        incoming["preferred_name"] = (payload.preferred_name or "").strip()
    if "date_of_birth" in sent:
        incoming["date_of_birth"] = (
            payload.date_of_birth.isoformat() if payload.date_of_birth else None
        )
    return await _save_step(
        request=request,
        user=user,
        session=session,
        step="profile",
        persist={"profile": incoming},
        timezone=payload.timezone,
    )


@patient_router.put("/history", response_model=PatientOnboardingState)
async def save_history_step(
    payload: HistoryStepRequest,
    request: Request,
    user: User = Depends(require_role(UserRole.PATIENT)),
    session: AsyncSession = Depends(get_session),
) -> PatientOnboardingState:
    return await _save_step(
        request=request,
        user=user,
        session=session,
        step="history",
        persist={
            "history": {
                "structured": {
                    "conditions": payload.conditions,
                    "surgeries": payload.surgeries,
                    "medications": payload.medications,
                },
                "free_text": payload.history_free_text,
            },
            "practical_limitations": {
                "items": payload.limitation_items,
                "free_text": payload.limitations_free_text,
            },
        },
    )


@patient_router.put("/goals", response_model=PatientOnboardingState)
async def save_goals_step(
    payload: GoalsStepRequest,
    request: Request,
    user: User = Depends(require_role(UserRole.PATIENT)),
    session: AsyncSession = Depends(get_session),
) -> PatientOnboardingState:
    return await _save_step(
        request=request,
        user=user,
        session=session,
        step="goals",
        persist={"goals": {"chips": payload.chips, "free_text": payload.free_text}},
    )


@patient_router.put("/experience", response_model=PatientOnboardingState)
async def save_experience_step(
    payload: ExperienceStepRequest,
    request: Request,
    user: User = Depends(require_role(UserRole.PATIENT)),
    session: AsyncSession = Depends(get_session),
) -> PatientOnboardingState:
    return await _save_step(
        request=request,
        user=user,
        session=session,
        step="experience",
        persist={
            "previous_exercise_history": {
                "experiences": payload.experiences,
                "free_text": payload.free_text,
            }
        },
    )


# --- Clinician / admin views ---------------------------------------------------


def _summary(patient: Patient, name: str | None, email: str | None) -> PatientSummary:
    return PatientSummary(
        id=patient.id,
        clinic_id=patient.clinic_id,
        assigned_clinician_id=patient.assigned_clinician_id,
        user_id=patient.user_id,
        name=name,
        email=email,
        onboarding_status=patient.onboarding_status,
        missing_fields=list(patient.missing_fields),
        timezone=patient.timezone,
        created_at=patient.created_at,
    )


@manage_router.get("/dashboard", response_model=list[PatientDashboardEntry])
async def patient_dashboard(
    _staff: User = Depends(require_role(*_PATIENT_MANAGERS)),
    session: AsyncSession = Depends(get_session),
) -> list[PatientDashboardEntry]:
    """The clinician dashboard rows (plan §6.2): patient list with the data
    the status chips need — onboarding state, latest assessment status, live
    plan status, and needs-review-by-date surfacing (plan §5: plans never
    auto-expire; the dashboard flags them)."""
    user = _staff
    clinic_ids = await caller_clinic_ids(session, user)
    if not clinic_ids:
        return []

    rows = await session.execute(
        select(Patient, User.name, User.email, PatientInvitation.patient_name)
        .outerjoin(User, Patient.user_id == User.id)
        .outerjoin(PatientInvitation, PatientInvitation.patient_id == Patient.id)
        .where(Patient.clinic_id.in_(clinic_ids))
        .order_by(Patient.created_at)
    )
    patients = [
        (patient, name or invitation_name, email)
        for patient, name, email, invitation_name in rows
    ]
    patient_ids = [patient.id for patient, _, _ in patients]

    # Latest assessment per patient (IN_PROGRESS sorts last by recency — the
    # "latest" is by created_at descending, reduced in Python).
    latest_assessments: dict[uuid.UUID, Assessment] = {}
    if patient_ids:
        for assessment in await session.scalars(
            select(Assessment)
            .where(Assessment.patient_id.in_(patient_ids))
            .order_by(Assessment.created_at.desc())
        ):
            latest_assessments.setdefault(assessment.patient_id, assessment)

    live_plans: dict[uuid.UUID, CarePlan] = {}
    if patient_ids:
        for plan in await session.scalars(
            select(CarePlan)
            .where(
                CarePlan.patient_id.in_(patient_ids),
                CarePlan.status != CarePlanStatus.ARCHIVED,
            )
            .order_by(CarePlan.created_at.desc())
        ):
            live_plans.setdefault(plan.patient_id, plan)

    today = datetime.now(UTC).date()
    entries: list[PatientDashboardEntry] = []
    for patient, name, email in patients:
        latest = latest_assessments.get(patient.id)
        live = live_plans.get(patient.id)
        entries.append(
            PatientDashboardEntry(
                **_summary(patient, name, email).model_dump(),
                latest_assessment_id=latest.id if latest else None,
                latest_assessment_status=latest.status if latest else None,
                plan_id=live.id if live else None,
                plan_status=live.status if live else None,
                review_date=live.review_date if live else None,
                needs_review=bool(
                    live is not None
                    and live.status in (CarePlanStatus.APPROVED, CarePlanStatus.PAUSED)
                    and live.review_date is not None
                    and live.review_date <= today
                ),
            )
        )
    return entries


@manage_router.get("", response_model=list[PatientSummary])
async def list_patients(
    _staff: User = Depends(require_role(*_PATIENT_MANAGERS)),
    session: AsyncSession = Depends(get_session),
) -> list[PatientSummary]:
    user = _staff
    clinic_ids = await caller_clinic_ids(session, user)
    if not clinic_ids:
        return []
    rows = await session.execute(
        select(Patient, User.name, User.email, PatientInvitation.patient_name)
        .outerjoin(User, Patient.user_id == User.id)
        .outerjoin(PatientInvitation, PatientInvitation.patient_id == Patient.id)
        .where(Patient.clinic_id.in_(clinic_ids))
        .order_by(Patient.created_at)
    )
    return [
        _summary(
            patient,
            name or invitation_name,
            email,
        )
        for patient, name, email, invitation_name in rows
    ]


@manage_router.get("/{patient_id}", response_model=PatientDetail)
async def get_patient(
    patient_id: uuid.UUID,
    request: Request,
    _staff: User = Depends(require_role(*_PATIENT_MANAGERS)),
    session: AsyncSession = Depends(get_session),
) -> PatientDetail:
    user = _staff
    patient = await session.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found"
        )
    if patient.clinic_id not in await caller_clinic_ids(session, user):
        # Cross-clinic access is a flat 403 (RBAC scope, plan §6.3).
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    name: str | None = None
    email: str | None = None
    if patient.user_id is not None:
        linked = await session.get(User, patient.user_id)
        if linked is not None:
            name, email = linked.name, linked.email
    else:
        invitation = await session.scalar(
            select(PatientInvitation).where(
                PatientInvitation.patient_id == patient.id,
                PatientInvitation.consumed_at.is_(None),
            )
        )
        if invitation is not None:
            name, email = invitation.patient_name, invitation.patient_email

    await record_audit(
        session,
        action="VIEW_PATIENT",
        actor_id=user.id,
        actor_role=user.role,
        target_type="patient",
        target_id=patient.id,
        request=request,
        salt=get_settings().session_secret,
    )
    await session.flush()

    summary = _summary(patient, name, email)
    return PatientDetail(
        **summary.model_dump(),
        profile=dict(patient.profile),
        history=dict(patient.history),
        goals=dict(patient.goals),
        practical_limitations=dict(patient.practical_limitations),
        previous_exercise_history=dict(patient.previous_exercise_history),
    )
