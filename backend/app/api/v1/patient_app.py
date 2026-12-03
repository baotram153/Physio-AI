"""Patient app routes (plan §6.2, §6.3, §9 task 9).

The signed-in patient's own Today view, Plan tab, feedback logging and
History. Role-gated at BOTH the router and each endpoint (defense in depth),
and pinned to the caller's own patient record via `own_patient` — a patient
can never address another patient's data.

Clinician approval gate (AGENTS.md): only an APPROVED plan — or a PAUSED
one, which was approved before the pause — is ever returned here; drafts,
pending reviews and AI revisions never reach a patient.

The patient-local day is computed server-side in the patient's timezone
(`app.services.patient_day`, stdlib zoneinfo) — the client clock is never
authoritative, so feedback dates can't be tampered with (plan §5).
"""

import uuid
from collections import defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.scope import own_patient
from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.deps import require_role
from app.db.session import get_session
from app.models import CarePlan, Feedback, Patient, PlanApproval, PlanItem, User
from app.models.enums import (
    CarePlanStatus,
    FeedbackCompletion,
    IllustrationKey,
    SymptomDuration,
    SymptomOnset,
    SymptomResponse,
    UserRole,
    enum_or_none,
)
from app.schemas.patient_app import (
    FeedbackBarrier,
    FeedbackLogRequest,
    HistoryDay,
    PatientExercise,
    PatientFeedbackOut,
    PatientHistory,
    PatientPlanItem,
    PatientPlanSummary,
    PatientPlanView,
    TodayItem,
    TodayView,
)
from app.services import patient_day
from app.services.plan.items import dosage_from_json

router = APIRouter(
    prefix="/patients/me",
    tags=["patient-app"],
    dependencies=[Depends(require_role(UserRole.PATIENT))],
)

# Plans a patient may see: approved, or approved-then-paused (plan §3.1).
_VISIBLE_STATUSES = (CarePlanStatus.APPROVED, CarePlanStatus.PAUSED)
HISTORY_DAYS = 28
HISTORY_ENTRY_LIMIT = 200


# --- Read helpers ------------------------------------------------------------------


async def _visible_plan(session: AsyncSession, patient_id: uuid.UUID) -> CarePlan | None:
    """The patient's current program. Approving a plan archives every other
    live plan in the same transaction, so at most one row matches; the
    ordering only makes the choice deterministic."""
    return await session.scalar(
        select(CarePlan)
        .where(CarePlan.patient_id == patient_id, CarePlan.status.in_(_VISIBLE_STATUSES))
        .order_by(CarePlan.created_at.desc())
        .limit(1)
    )


async def _plan_summary(session: AsyncSession, plan: CarePlan) -> PatientPlanSummary:
    row = (
        await session.execute(
            select(PlanApproval.approved_at, User.name)
            .outerjoin(User, PlanApproval.approved_by == User.id)
            .where(PlanApproval.care_plan_id == plan.id)
            .order_by(PlanApproval.approved_at.desc())
            .limit(1)
        )
    ).first()
    return PatientPlanSummary(
        id=plan.id,
        status=plan.status,
        review_date=plan.review_date,
        approved_at=row[0] if row else None,
        approved_by_name=row[1] if row else None,
    )


async def _active_items(session: AsyncSession, plan_id: uuid.UUID) -> list[PlanItem]:
    return list(
        await session.scalars(
            select(PlanItem)
            .where(PlanItem.care_plan_id == plan_id, PlanItem.is_active.is_(True))
            .order_by(PlanItem.order, PlanItem.created_at)
        )
    )


def _text_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [entry for entry in value if isinstance(entry, str)]


def _optional_text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _exercise(snapshot: object) -> PatientExercise:
    data = snapshot if isinstance(snapshot, dict) else {}
    return PatientExercise(
        name=_optional_text(data.get("name")) or "Exercise",
        category=_optional_text(data.get("category")),
        illustration_key=enum_or_none(IllustrationKey, _optional_text(data.get("illustrationKey"))),
        instructions=_text_list(data.get("instructions")),
        precautions=_text_list(data.get("precautions")),
        equipment=_text_list(data.get("equipment")),
    )


def _item_out(item: PlanItem) -> PatientPlanItem:
    return PatientPlanItem(
        id=item.id,
        exercise=_exercise(item.exercise_snapshot),
        dosage=dosage_from_json(item.dosage),
        schedule_days=sorted({day for day in item.schedule_days if 0 <= day <= 6}),
        rationale=item.rationale,
        cautions=item.cautions,
        order=item.order,
    )


def _barriers(raw: object) -> list[FeedbackBarrier]:
    barriers: list[FeedbackBarrier] = []
    if not isinstance(raw, list):
        return barriers
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        try:
            barriers.append(FeedbackBarrier.model_validate(entry))
        except ValueError:
            continue
    return barriers


def _feedback_out(row: Feedback, exercise_name: str | None) -> PatientFeedbackOut:
    return PatientFeedbackOut(
        id=row.id,
        plan_item_id=row.plan_item_id,
        date=row.date,
        completion=row.completion,
        sessions_done=row.sessions_done,
        sets_done=row.sets_done,
        reps_done=row.reps_done,
        difficulty=row.difficulty,
        symptom_response=enum_or_none(SymptomResponse, row.symptom_response),
        symptom_onset=enum_or_none(SymptomOnset, row.symptom_onset),
        symptom_duration=enum_or_none(SymptomDuration, row.symptom_duration),
        barriers=_barriers(row.barriers),
        note=row.note,
        exercise_name=exercise_name,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


# --- Today ------------------------------------------------------------------------


@router.get("/today", response_model=TodayView)
async def get_today(
    user: User = Depends(require_role(UserRole.PATIENT)),
    session: AsyncSession = Depends(get_session),
) -> TodayView:
    """The Today view: exercises scheduled on the patient-local weekday, each
    with the feedback already logged for today (if any)."""
    patient = await own_patient(session, user)
    zone = patient_day.resolve_timezone(patient.timezone)
    today = patient_day.patient_local_date(patient_day.utc_now(), zone.key)

    plan = await _visible_plan(session, patient.id)
    if plan is None:
        return TodayView(
            date=today,
            weekday=patient_day.weekday_index(today),
            timezone=zone.key,
            plan=None,
            review_due=False,
            can_log=False,
            items=[],
            completed_count=0,
            total_count=0,
        )

    scheduled = [
        item
        for item in await _active_items(session, plan.id)
        if patient_day.is_scheduled_on(item.schedule_days, today)
    ]
    logged: dict[uuid.UUID, Feedback] = {}
    if scheduled:
        for row in await session.scalars(
            select(Feedback).where(
                Feedback.plan_item_id.in_([item.id for item in scheduled]),
                Feedback.date == today,
            )
        ):
            logged[row.plan_item_id] = row

    items: list[TodayItem] = []
    for item in scheduled:
        out = _item_out(item)
        feedback = logged.get(item.id)
        items.append(
            TodayItem(
                item=out,
                feedback=_feedback_out(feedback, out.exercise.name) if feedback else None,
            )
        )
    completed = sum(
        1
        for entry in items
        if entry.feedback is not None
        and entry.feedback.completion is not FeedbackCompletion.SKIPPED
    )
    return TodayView(
        date=today,
        weekday=patient_day.weekday_index(today),
        timezone=zone.key,
        plan=await _plan_summary(session, plan),
        review_due=patient_day.is_review_due(plan.review_date, today),
        can_log=plan.status is CarePlanStatus.APPROVED,
        items=items,
        completed_count=completed,
        total_count=len(items),
    )


# --- Plan tab -----------------------------------------------------------------------


@router.get("/plan", response_model=PatientPlanView)
async def get_my_plan(
    user: User = Depends(require_role(UserRole.PATIENT)),
    session: AsyncSession = Depends(get_session),
) -> PatientPlanView:
    """The full approved plan (the UI groups items by weekday) plus the
    review-date banner state and the clinician attribution."""
    patient = await own_patient(session, user)
    zone = patient_day.resolve_timezone(patient.timezone)
    today = patient_day.patient_local_date(patient_day.utc_now(), zone.key)
    plan = await _visible_plan(session, patient.id)
    if plan is None:
        return PatientPlanView(
            today=today, timezone=zone.key, plan=None, review_due=False, items=[]
        )
    return PatientPlanView(
        today=today,
        timezone=zone.key,
        plan=await _plan_summary(session, plan),
        review_due=patient_day.is_review_due(plan.review_date, today),
        items=[_item_out(item) for item in await _active_items(session, plan.id)],
    )


# --- Feedback -----------------------------------------------------------------------


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan item not found")


async def _loggable_item(
    session: AsyncSession, patient: Patient, plan_item_id: uuid.UUID
) -> PlanItem:
    """The plan item, provided it belongs to the caller's live APPROVED plan.

    The plan row is locked so a concurrent clinician pause (which takes the
    same lock) cannot interleave with the log."""
    item = await session.get(PlanItem, plan_item_id)
    if item is None:
        raise _not_found()
    plan = await session.scalar(
        select(CarePlan).where(CarePlan.id == item.care_plan_id).with_for_update()
    )
    # Unapproved plans are invisible to patients: their items are a plain 404.
    if (
        plan is None
        or plan.patient_id != patient.id
        or plan.status not in (*_VISIBLE_STATUSES, CarePlanStatus.ARCHIVED)
    ):
        raise _not_found()
    if plan.status is CarePlanStatus.PAUSED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail={"code": "plan_paused"}
        )
    if plan.status is CarePlanStatus.ARCHIVED or not item.is_active:
        # A newer approved plan replaced this one since the page loaded.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail={"code": "plan_superseded"}
        )
    return item


@router.put("/feedback/{plan_item_id}", response_model=PatientFeedbackOut)
async def log_feedback(
    plan_item_id: uuid.UUID,
    payload: FeedbackLogRequest,
    request: Request,
    user: User = Depends(require_role(UserRole.PATIENT)),
    session: AsyncSession = Depends(get_session),
) -> PatientFeedbackOut:
    """Log (or re-log) today's session for one plan item.

    One row per `(plan_item_id, date)` — enforced by the DB unique index and
    written as an atomic upsert, so a double-submit or a replayed offline
    draft updates the day's row instead of duplicating it. The date is the
    patient-local day, computed here."""
    patient = await own_patient(session, user)
    item = await _loggable_item(session, patient, plan_item_id)
    today = patient_day.patient_local_date(patient_day.utc_now(), patient.timezone)
    if payload.expected_date is not None and payload.expected_date != today:
        # A replayed offline log from another day: never re-date it.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail={"code": "day_changed"}
        )

    # Session counts are only recorded for items prescribed more than once a
    # day, and never beyond the prescription.
    dosage = dosage_from_json(item.dosage)
    per_day = dosage.sessions_per_day if dosage else None
    sessions_done = payload.sessions_done if per_day is not None and per_day > 1 else None
    if sessions_done is not None and per_day is not None and sessions_done > per_day:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "sessions_exceed_prescription", "max": per_day},
        )

    values: dict[str, object] = {
        "completion": payload.completion,
        "sessions_done": sessions_done,
        "sets_done": payload.sets_done,
        "reps_done": payload.reps_done,
        "difficulty": payload.difficulty,
        "symptom_response": payload.symptom_response,
        "symptom_onset": payload.symptom_onset,
        "symptom_duration": payload.symptom_duration,
        "barriers": [barrier.model_dump(mode="json") for barrier in payload.barriers],
        "note": payload.note,
    }
    insert = pg_insert(Feedback).values(
        id=uuid.uuid4(),
        plan_item_id=item.id,
        patient_id=patient.id,
        date=today,
        **values,
    )
    statement = insert.on_conflict_do_update(
        index_elements=[Feedback.plan_item_id, Feedback.date],
        set_={
            **{column: insert.excluded[column] for column in values},
            "updated_at": func.now(),
        },
    ).returning(Feedback.id)
    feedback_id = (await session.execute(statement)).scalar_one()
    row = await session.get(Feedback, feedback_id, populate_existing=True)
    if row is None:  # pragma: no cover — the upsert just returned this id
        raise _not_found()

    await record_audit(
        session,
        action="LOG_FEEDBACK",
        actor_id=user.id,
        actor_role=user.role,
        target_type="feedback",
        target_id=row.id,
        # IDs only — the feedback content is health data (no PHI in audit).
        payload={"patientId": str(patient.id), "planItemId": str(item.id)},
        request=request,
        salt=get_settings().session_secret,
    )
    await session.flush()
    return _feedback_out(row, _exercise(item.exercise_snapshot).name)


# --- History ------------------------------------------------------------------------


@router.get("/feedback", response_model=PatientHistory)
async def get_my_history(
    user: User = Depends(require_role(UserRole.PATIENT)),
    session: AsyncSession = Depends(get_session),
) -> PatientHistory:
    """The History tab: a 28-day heat-strip of patient-local days plus the
    feedback timeline (most recent first). Feedback references the PlanItem
    it was logged against, so history survives plan revisions."""
    patient = await own_patient(session, user)
    zone = patient_day.resolve_timezone(patient.timezone)
    today = patient_day.patient_local_date(patient_day.utc_now(), zone.key)

    rows = await session.execute(
        select(Feedback, PlanItem.exercise_snapshot)
        .outerjoin(PlanItem, Feedback.plan_item_id == PlanItem.id)
        .where(Feedback.patient_id == patient.id)
        .order_by(Feedback.date.desc(), Feedback.created_at.desc())
        .limit(HISTORY_ENTRY_LIMIT)
    )

    window = patient_day.recent_days(today, HISTORY_DAYS)
    counts: dict[date, dict[FeedbackCompletion, int]] = defaultdict(
        lambda: dict.fromkeys(FeedbackCompletion, 0)
    )
    strip_rows = await session.execute(
        select(Feedback.date, Feedback.completion, func.count())
        .where(
            Feedback.patient_id == patient.id,
            Feedback.date >= today - timedelta(days=HISTORY_DAYS - 1),
            Feedback.date <= today,
        )
        .group_by(Feedback.date, Feedback.completion)
    )
    for day, completion, count in strip_rows:
        counts[day][completion] = count

    return PatientHistory(
        today=today,
        timezone=zone.key,
        days=[
            HistoryDay(
                date=day,
                full=counts[day][FeedbackCompletion.FULL],
                partial=counts[day][FeedbackCompletion.PARTIAL],
                skipped=counts[day][FeedbackCompletion.SKIPPED],
            )
            for day in window
        ],
        entries=[
            _feedback_out(row, _exercise(snapshot).name if snapshot else None)
            for row, snapshot in rows
        ],
    )
