"""Care-plan routes (plan §6.3, §3.1, §9 task 8).

The plan-review surface: create a DRAFT, read the full review context
(items, revision history, cumulative diff, required-info gate), save manual
edits (optimistic-locked, clamped, snapshot-per-save), start AI draft
generation and revision jobs, approve (single transaction: optimistic-lock
check → archive any existing approved plan → APPROVED + PlanApproval row),
and pause/resume.

All status changes go through the pure state machine
(`app.services/plan/state_machine.py`) — the only path to a transition
(plan §3.1).
"""

import uuid
from collections.abc import Sequence
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import ValidationError
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.generate_plan import latest_verified_assessment
from app.ai.jobs.plan_persistence import (
    load_catalogue,
    load_current_items,
    plan_item_to_data,
    write_plan_revision,
)
from app.api.v1.scope import live_plan_for_patient, scoped_care_plan, scoped_patient
from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.deps import require_role
from app.db.session import get_session
from app.jobs.enqueue import create_job_record, defer_job
from app.models import (
    CarePlan,
    Exercise,
    JobRecord,
    Patient,
    PlanApproval,
    PlanItem,
    PlanRevision,
    User,
)
from app.models.enums import (
    AuthorType,
    CarePlanStatus,
    JobType,
    UserRole,
)
from app.schemas.job import JobAcceptedResponse
from app.schemas.plan import (
    CarePlanDetail,
    CarePlanSummary,
    PlanApprovalOut,
    PlanApprovalRequest,
    PlanCreateRequest,
    PlanItemOut,
    PlanItemsUpdateRequest,
    PlanRevisionOut,
    PlanRevisionRequest,
    PlanSaveResponse,
)
from app.services.plan.clamp import clamp_plan_items
from app.services.plan.diff import PlanDiff, compute_plan_diff
from app.services.plan.items import PlanItemData
from app.services.plan.state_machine import (
    InvalidPlanTransitionError,
    can_transition,
    transition,
)
from app.services.required_info import missing_required_info

router = APIRouter(
    prefix="/care-plans",
    tags=["care-plans"],
    dependencies=[Depends(require_role(UserRole.ADMIN, UserRole.CLINICIAN))],
)

_STAFF = (UserRole.ADMIN, UserRole.CLINICIAN)

# Review-date default suggestion (plan §6.2): +4 weeks.
REVIEW_DATE_DEFAULT_DAYS = 28


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _summary(plan: CarePlan) -> CarePlanSummary:
    return CarePlanSummary(
        id=plan.id,
        patient_id=plan.patient_id,
        clinician_id=plan.clinician_id,
        status=plan.status,
        review_date=plan.review_date,
        version=plan.version,
        created_at=plan.created_at,
        updated_at=plan.updated_at,
    )


def _snapshot_name(snapshot: object) -> str:
    if isinstance(snapshot, dict):
        name = snapshot.get("name")
        if isinstance(name, str):
            return name
    return "Unknown exercise"


def _item_out(row: PlanItem) -> PlanItemOut:
    return PlanItemOut(
        id=row.id,
        exercise_id=row.exercise_id,
        exercise_name=_snapshot_name(row.exercise_snapshot),
        exercise_snapshot=dict(row.exercise_snapshot),
        dosage=dict(row.dosage),
        schedule_days=list(row.schedule_days),
        rationale=row.rationale,
        cautions=row.cautions,
        progression_note=row.progression_note,
        order=row.order,
    )


def _parse_snapshot(snapshot: Sequence[object]) -> list[PlanItemData]:
    """Defensively parse a revision snapshot back into the canonical model —
    the same Pydantic contract that wrote it."""
    parsed: list[PlanItemData] = []
    for entry in snapshot:
        if isinstance(entry, dict):
            try:
                parsed.append(PlanItemData.model_validate(entry))
            except ValidationError:
                continue
    return parsed


def _revision_out(revision: PlanRevision) -> PlanRevisionOut:
    diff = None
    if revision.diff is not None:
        try:
            diff = PlanDiff.model_validate(revision.diff)
        except ValidationError:
            diff = None
    return PlanRevisionOut(
        id=revision.id,
        revision_number=revision.revision_number,
        author_type=revision.author_type,
        clinician_prompt=revision.clinician_prompt,
        diff=diff,
        item_count=len(revision.snapshot),
        created_at=revision.created_at,
    )


async def _required_missing(session: AsyncSession, patient_id: uuid.UUID) -> list[str]:
    patient = await session.get(Patient, patient_id)
    if patient is None:
        return ["assessment.verified"]
    assessment = await latest_verified_assessment(session, patient_id)
    return missing_required_info(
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


async def _detail(session: AsyncSession, plan: CarePlan) -> CarePlanDetail:
    # Mutating endpoints changed `plan`. Flush first (a plain refresh would
    # discard un-flushed dirty state), then refresh explicitly — the UPDATE's
    # server-onupdate column cannot be lazy-loaded in async context.
    await session.flush()
    await session.refresh(plan)
    item_rows = await load_current_items(session, plan.id)
    revision_rows = list(
        await session.scalars(
            select(PlanRevision)
            .where(PlanRevision.care_plan_id == plan.id)
            .order_by(PlanRevision.revision_number)
        )
    )
    approval_row = await session.scalar(
        select(PlanApproval)
        .where(PlanApproval.care_plan_id == plan.id)
        .order_by(PlanApproval.approved_at.desc())
        .limit(1)
    )

    # Cumulative diff (plan §3): revision #1 → current items — the net effect
    # of the whole request-changes conversation.
    cumulative: PlanDiff | None = None
    if revision_rows and revision_rows[0].revision_number == 1:
        before = _parse_snapshot(revision_rows[0].snapshot)
        current = [row for row in (plan_item_to_data(r) for r in item_rows) if row]
        exercise_ids = {item.exercise_id for item in before} | {
            item.exercise_id for item in current
        }
        names: dict[uuid.UUID, str] = {}
        if exercise_ids:
            for exercise in await session.scalars(
                select(Exercise).where(Exercise.id.in_(exercise_ids))
            ):
                names[exercise.id] = exercise.name
        cumulative = compute_plan_diff(before, current, exercise_names=names)

    approval = (
        PlanApprovalOut(
            approved_by=approval_row.approved_by,
            approved_at=approval_row.approved_at,
            snapshot_revision_id=approval_row.snapshot_revision_id,
        )
        if approval_row is not None
        else None
    )

    mock_mode = bool(
        await session.scalar(
            select(
                exists().where(
                    JobRecord.care_plan_id == plan.id,
                    JobRecord.type.in_((JobType.PLAN_DRAFT, JobType.PLAN_REVISION)),
                    JobRecord.mock_mode.is_(True),
                )
            )
        )
    )

    return CarePlanDetail(
        **_summary(plan).model_dump(),
        items=[_item_out(row) for row in item_rows],
        revisions=[_revision_out(row) for row in revision_rows],
        latest_approval=approval,
        cumulative_diff=cumulative,
        required_missing=await _required_missing(session, plan.patient_id),
        mock_mode=mock_mode,
    )


# --- Create + reads --------------------------------------------------------------


@router.post("", response_model=CarePlanSummary, status_code=status.HTTP_201_CREATED)
async def create_care_plan(
    payload: PlanCreateRequest,
    request: Request,
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> CarePlanSummary:
    """Start the plan flow: a new draft is blocked while another plan is
    mid-review (DRAFT/PENDING_REVIEW/CHANGES_REQUESTED) for the patient —
    but allowed alongside an APPROVED/PAUSED plan, which the new approval
    supersedes (plan §3.1)."""
    user = staff
    patient = await scoped_patient(session, user, payload.patient_id)
    existing = await live_plan_for_patient(session, patient.id)
    if existing is not None and existing.status in (
        CarePlanStatus.DRAFT,
        CarePlanStatus.PENDING_REVIEW,
        CarePlanStatus.CHANGES_REQUESTED,
    ):
        raise _conflict("Patient already has a plan under review")

    plan = CarePlan(
        patient_id=patient.id,
        clinician_id=user.id,
        status=CarePlanStatus.DRAFT,
    )
    session.add(plan)
    await session.flush()
    await record_audit(
        session,
        action="CREATE_PLAN",
        actor_id=user.id,
        actor_role=user.role,
        target_type="care_plan",
        target_id=plan.id,
        payload={"patientId": str(patient.id)},
        request=request,
        salt=get_settings().session_secret,
    )
    return _summary(plan)


@router.get("", response_model=list[CarePlanSummary])
async def list_care_plans(
    patient_id: uuid.UUID = Query(),
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> list[CarePlanSummary]:
    user = staff
    patient = await scoped_patient(session, user, patient_id)
    rows = await session.scalars(
        select(CarePlan)
        .where(CarePlan.patient_id == patient.id)
        .order_by(CarePlan.created_at.desc())
    )
    return [_summary(row) for row in rows]


@router.get("/{care_plan_id}", response_model=CarePlanDetail)
async def get_care_plan(
    care_plan_id: uuid.UUID,
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> CarePlanDetail:
    user = staff
    plan, _patient = await scoped_care_plan(session, user, care_plan_id)
    return await _detail(session, plan)


# --- Manual builder / inline edit ------------------------------------------------


@router.put("/{care_plan_id}/items", response_model=PlanSaveResponse)
async def save_plan_items(
    care_plan_id: uuid.UUID,
    payload: PlanItemsUpdateRequest,
    request: Request,
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> PlanSaveResponse:
    """Snapshot-on-every-save (plan §3): a clinician item save writes a new
    PlanRevision (author CLINICIAN), brings the PlanItems in line, and bumps
    the optimistic-lock version. Dosage is clamped to the catalogue's
    prescription parameters with violations surfaced for review."""
    user = staff
    plan, patient = await scoped_care_plan(
        session, user, care_plan_id, for_update=True
    )
    if plan.version != payload.expected_version:
        raise _conflict("Plan changed since you loaded it — reload to continue")
    if not can_transition(plan.status, "SAVE_ITEMS"):
        raise _conflict(f"Plan items cannot be saved while {plan.status.value}")

    proposed = [
        PlanItemData(
            exercise_id=item.exercise_id,
            dosage=item.dosage,
            schedule_days=item.schedule_days,
            rationale=item.rationale,
            cautions=list(item.cautions),
            progression_note=item.progression_note,
        )
        for item in payload.items
    ]
    catalogue, exercises_by_id = await load_catalogue(session)
    clamped = clamp_plan_items(proposed, catalogue)
    if proposed and not clamped.items:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "code": "no_valid_items",
                "violations": [v.model_dump(mode="json") for v in clamped.violations],
            },
        )

    # The revision's diff vs the items being replaced — always computed
    # server-side (plan §4), manual saves included.
    previous_rows = await load_current_items(session, plan.id)
    previous = [row for row in (plan_item_to_data(r) for r in previous_rows) if row]
    diff = compute_plan_diff(
        previous,
        clamped.items,
        exercise_names={e.exercise_id: e.name for e in catalogue},
    )

    await write_plan_revision(
        session,
        care_plan_id=plan.id,
        items=clamped.items,
        exercises_by_id=exercises_by_id,
        author_type=AuthorType.CLINICIAN,
        author_user_id=user.id,
        diff=diff,
    )

    plan.status = transition(plan.status, "SAVE_ITEMS")
    plan.version += 1
    await record_audit(
        session,
        action="EDIT_PLAN",
        actor_id=user.id,
        actor_role=user.role,
        target_type="care_plan",
        target_id=plan.id,
        payload={
            "patientId": str(patient.id),
            "itemCount": len(clamped.items),
            "violationCount": len(clamped.violations),
        },
        request=request,
        salt=get_settings().session_secret,
    )
    detail = await _detail(session, plan)
    return PlanSaveResponse(**detail.model_dump(), violations=clamped.violations)


# --- AI job triggers ---------------------------------------------------------------


@router.post("/{care_plan_id}/draft", response_model=JobAcceptedResponse)
async def generate_plan_draft(
    care_plan_id: uuid.UUID,
    request: Request,
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> JobAcceptedResponse:
    """Start the AI draft job. The required-information gate (plan §4, spec
    flow step 4) blocks generation here — and again inside the job — until
    the clinician resolves the gaps."""
    user = staff
    plan, patient = await scoped_care_plan(session, user, care_plan_id)
    if not can_transition(plan.status, "GENERATE_DRAFT"):
        raise _conflict(f"Draft generation is not available while {plan.status.value}")

    missing = await _required_missing(session, patient.id)
    if missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "required_info_missing", "missing": missing},
        )

    record = create_job_record(
        session,
        job_type=JobType.PLAN_DRAFT,
        clinic_id=patient.clinic_id,
        care_plan_id=plan.id,
    )
    await record_audit(
        session,
        action="GENERATE_PLAN_DRAFT",
        actor_id=user.id,
        actor_role=user.role,
        target_type="care_plan",
        target_id=plan.id,
        payload={"patientId": str(patient.id)},
        request=request,
        salt=get_settings().session_secret,
    )
    await session.commit()
    await defer_job(
        "plan_draft",
        job_record_id=str(record.id),
        patient_id=str(patient.id),
        care_plan_id=str(plan.id),
    )
    return JobAcceptedResponse(job_id=record.id, mock_mode=record.mock_mode)


@router.post("/{care_plan_id}/revisions", response_model=JobAcceptedResponse)
async def request_plan_revision(
    care_plan_id: uuid.UUID,
    payload: PlanRevisionRequest,
    request: Request,
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> JobAcceptedResponse:
    """Alternative flow 6: the clinician's natural-language instruction.
    Moves the plan to CHANGES_REQUESTED; the AI revision job (diff computed
    server-side) brings it back to PENDING_REVIEW. No hard cap on iterations
    (plan §5)."""
    user = staff
    plan, patient = await scoped_care_plan(
        session, user, care_plan_id, for_update=True
    )
    try:
        plan.status = transition(plan.status, "SUBMIT_CHANGES")
    except InvalidPlanTransitionError as exc:
        raise _conflict(
            f"Request changes is not available while {plan.status.value}"
        ) from exc

    record = create_job_record(
        session,
        job_type=JobType.PLAN_REVISION,
        clinic_id=patient.clinic_id,
        care_plan_id=plan.id,
    )
    await record_audit(
        session,
        action="REQUEST_PLAN_CHANGES",
        actor_id=user.id,
        actor_role=user.role,
        target_type="care_plan",
        target_id=plan.id,
        payload={"patientId": str(patient.id), "promptLength": len(payload.prompt)},
        request=request,
        salt=get_settings().session_secret,
    )
    await session.commit()
    await defer_job(
        "plan_revision",
        job_record_id=str(record.id),
        care_plan_id=str(plan.id),
        clinician_prompt=payload.prompt,
    )
    return JobAcceptedResponse(job_id=record.id, mock_mode=record.mock_mode)


# --- Approve / pause / resume ------------------------------------------------------


@router.post("/{care_plan_id}/approve", response_model=CarePlanDetail)
async def approve_care_plan(
    care_plan_id: uuid.UUID,
    payload: PlanApprovalRequest,
    request: Request,
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> CarePlanDetail:
    """Approve in a SINGLE transaction (plan §3.1): optimistic-lock check →
    archive any other live plan of the patient → APPROVED + immutable
    PlanApproval row. Even a bypassing bug cannot produce two live plans
    (the partial unique index backs this up)."""
    user = staff
    plan, patient = await scoped_care_plan(
        session, user, care_plan_id, for_update=True
    )
    if plan.version != payload.expected_version:
        raise _conflict("Plan changed since you loaded it — reload to continue")
    try:
        approved_status = transition(plan.status, "APPROVE")
    except InvalidPlanTransitionError as exc:
        raise _conflict(
            f"Plan cannot be approved while {plan.status.value}"
        ) from exc
    # An empty plan would replace the patient's live program with nothing —
    # stopping exercise is what Pause is for.
    if not await load_current_items(session, plan.id):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "empty_plan"},
        )

    # Archive any other live plan of the patient FIRST — the partial unique
    # index (one APPROVED per patient) is enforced mid-transaction, so the
    # superseding UPDATE must not fire while the old row is still APPROVED.
    others = list(
        await session.scalars(
            select(CarePlan).where(
                CarePlan.patient_id == plan.patient_id,
                CarePlan.id != plan.id,
                CarePlan.status != CarePlanStatus.ARCHIVED,
            )
        )
    )
    for other in others:
        other.status = transition(other.status, "ARCHIVE")
    if others:
        await session.flush()

    plan.status = approved_status

    plan.review_date = payload.review_date or (
        date.today() + timedelta(days=REVIEW_DATE_DEFAULT_DAYS)
    )
    plan.version += 1

    latest_revision = await session.scalar(
        select(PlanRevision)
        .where(PlanRevision.care_plan_id == plan.id)
        .order_by(PlanRevision.revision_number.desc())
        .limit(1)
    )
    session.add(
        PlanApproval(
            care_plan_id=plan.id,
            approved_by=user.id,
            snapshot_revision_id=latest_revision.id if latest_revision else None,
        )
    )
    await record_audit(
        session,
        action="APPROVE_PLAN",
        actor_id=user.id,
        actor_role=user.role,
        target_type="care_plan",
        target_id=plan.id,
        payload={
            "patientId": str(patient.id),
            "reviewDate": plan.review_date.isoformat(),
            "revisionNumber": latest_revision.revision_number if latest_revision else 0,
        },
        request=request,
        salt=get_settings().session_secret,
    )
    return await _detail(session, plan)


@router.post("/{care_plan_id}/pause", response_model=CarePlanSummary)
async def pause_care_plan(
    care_plan_id: uuid.UUID,
    request: Request,
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> CarePlanSummary:
    user = staff
    plan, patient = await scoped_care_plan(
        session, user, care_plan_id, for_update=True
    )
    try:
        plan.status = transition(plan.status, "PAUSE")
    except InvalidPlanTransitionError as exc:
        raise _conflict(f"Plan cannot be paused while {plan.status.value}") from exc
    plan.version += 1
    await record_audit(
        session,
        action="PAUSE_PLAN",
        actor_id=user.id,
        actor_role=user.role,
        target_type="care_plan",
        target_id=plan.id,
        payload={"patientId": str(patient.id)},
        request=request,
        salt=get_settings().session_secret,
    )
    await session.flush()
    await session.refresh(plan)
    return _summary(plan)


@router.post("/{care_plan_id}/resume", response_model=CarePlanSummary)
async def resume_care_plan(
    care_plan_id: uuid.UUID,
    request: Request,
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> CarePlanSummary:
    user = staff
    plan, patient = await scoped_care_plan(
        session, user, care_plan_id, for_update=True
    )
    try:
        plan.status = transition(plan.status, "RESUME")
    except InvalidPlanTransitionError as exc:
        raise _conflict(f"Plan cannot be resumed while {plan.status.value}") from exc
    plan.version += 1
    await record_audit(
        session,
        action="RESUME_PLAN",
        actor_id=user.id,
        actor_role=user.role,
        target_type="care_plan",
        target_id=plan.id,
        payload={"patientId": str(patient.id)},
        request=request,
        salt=get_settings().session_secret,
    )
    await session.flush()
    await session.refresh(plan)
    return _summary(plan)
