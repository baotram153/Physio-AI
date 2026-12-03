"""DB-level tests for the patient app API (plan §9 task 9 done-when):

- the Today view computes the day server-side in the patient's timezone and
  lists only the items scheduled on that patient-local weekday,
- empty (no approved plan), paused and needs-review states,
- nothing unapproved ever reaches the patient (approval gate),
- feedback logging enforces one row per (plan_item_id, date), with the date
  computed server-side, and is blocked while the plan is paused,
- a patient can only ever reach their own plan items,
- the History tab returns the heat-strip window and the timeline.

The clock is pinned by monkeypatching `patient_day.utc_now`.
"""

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from tests.db.helpers import PASSWORD, make_user

from app.db.session import get_session
from app.main import create_app
from app.models import (
    AuditLog,
    CarePlan,
    Exercise,
    Feedback,
    Patient,
    PlanApproval,
    PlanItem,
    User,
)
from app.models.enums import (
    CarePlanStatus,
    ExerciseStatus,
    FeedbackCompletion,
    UserRole,
)
from app.services import patient_day

pytestmark = pytest.mark.db

# 2026-12-07 02:00 UTC is Sunday 2026-12-06, 21:00 in New York (EST).
SUNDAY_EVENING_NY = datetime(2026, 12, 7, 2, 0, tzinfo=UTC)
NY = "America/New_York"


# --- Fixtures -------------------------------------------------------------------


@pytest.fixture
def app(db_session: AsyncSession) -> FastAPI:
    async def _override() -> AsyncIterator[AsyncSession]:
        yield db_session
        await db_session.commit()

    application = create_app()
    application.dependency_overrides[get_session] = _override
    return application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[datetime]:
    """A settable "now": tests append/replace clock[0]."""
    now = [SUNDAY_EVENING_NY]
    monkeypatch.setattr(patient_day, "utc_now", lambda: now[0])
    return now


async def _login(client: httpx.AsyncClient, email: str) -> None:
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text


async def _patient_user(
    db_session: AsyncSession, clinic: Any, clinician: User, *, timezone: str = NY
) -> tuple[User, Patient]:
    user = await make_user(
        db_session, email=f"pt-{uuid.uuid4().hex[:6]}@example.com", role=UserRole.PATIENT
    )
    patient = Patient(
        clinic_id=clinic.id,
        user_id=user.id,
        assigned_clinician_id=clinician.id,
        timezone=timezone,
    )
    db_session.add(patient)
    await db_session.flush()
    return user, patient


async def _exercise(db_session: AsyncSession, name: str) -> Exercise:
    exercise = Exercise(
        name=f"{name} {uuid.uuid4().hex[:4]}",
        category="Knee",
        body_regions=["knee"],
        instructions=["Set up.", "Move slowly."],
        illustration_key="hinge",
        equipment=["Mat"],
        precautions=["Stop if pain exceeds 3/10."],
        min_sets=1,
        max_sets=4,
        min_reps=5,
        max_reps=15,
        min_rest_seconds=30,
        max_rest_seconds=120,
        status=ExerciseStatus.PUBLISHED,
        version=1,
    )
    db_session.add(exercise)
    await db_session.flush()
    return exercise


async def _plan(
    db_session: AsyncSession,
    patient: Patient,
    clinician: User,
    *,
    status: CarePlanStatus,
    schedules: list[list[int]],
    review_date: date | None = None,
) -> tuple[CarePlan, list[PlanItem]]:
    plan = CarePlan(
        patient_id=patient.id,
        clinician_id=clinician.id,
        status=status,
        review_date=review_date,
        version=1,
    )
    db_session.add(plan)
    await db_session.flush()
    items: list[PlanItem] = []
    for position, schedule in enumerate(schedules):
        exercise = await _exercise(db_session, f"Exercise {position}")
        item = PlanItem(
            care_plan_id=plan.id,
            exercise_id=exercise.id,
            exercise_version=1,
            exercise_snapshot={
                "name": exercise.name,
                "category": exercise.category,
                "illustrationKey": exercise.illustration_key,
                "instructions": exercise.instructions,
                "precautions": exercise.precautions,
                "equipment": exercise.equipment,
                "version": 1,
            },
            dosage={"sets": 3, "reps": 10, "holdSeconds": 5, "restSeconds": 45},
            schedule_days=schedule,
            rationale="Build quad tolerance.",
            cautions="Keep the knee soft.",
            order=position,
        )
        db_session.add(item)
        items.append(item)
    if status in (CarePlanStatus.APPROVED, CarePlanStatus.PAUSED):
        db_session.add(PlanApproval(care_plan_id=plan.id, approved_by=clinician.id))
    await db_session.flush()
    return plan, items


# --- Today ----------------------------------------------------------------------


async def test_today_uses_the_patient_local_weekday(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
    clock: list[datetime],
) -> None:
    user, patient = await _patient_user(db_session, clinics[0], clinician_a)
    _plan_row, (sunday_item, monday_item) = await _plan(
        db_session,
        patient,
        clinician_a,
        status=CarePlanStatus.APPROVED,
        schedules=[[6], [0]],
        review_date=date(2027, 1, 1),
    )
    await db_session.commit()
    await _login(client, user.email)

    body = (await client.get("/api/v1/patients/me/today")).json()
    # Monday in UTC, but still Sunday evening for a New York patient.
    assert body["date"] == "2026-12-06"
    assert body["weekday"] == 6
    assert body["timezone"] == NY
    assert [entry["item"]["id"] for entry in body["items"]] == [str(sunday_item.id)]
    assert body["can_log"] is True
    assert body["review_due"] is False
    assert body["plan"]["approved_by_name"] == clinician_a.name
    item = body["items"][0]["item"]
    assert item["dosage"] == {
        "sets": 3,
        "reps": 10,
        "hold_seconds": 5,
        "rest_seconds": 45,
        "sessions_per_day": None,
    }
    assert item["exercise"]["illustration_key"] == "hinge"
    assert item["exercise"]["instructions"] == ["Set up.", "Move slowly."]

    # Three hours later it is Monday in New York too.
    clock[0] = datetime(2026, 12, 7, 5, 0, tzinfo=UTC)
    body = (await client.get("/api/v1/patients/me/today")).json()
    assert body["date"] == "2026-12-07"
    assert [entry["item"]["id"] for entry in body["items"]] == [str(monday_item.id)]


async def test_unapproved_plans_never_reach_the_patient(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
    clock: list[datetime],
) -> None:
    user, patient = await _patient_user(db_session, clinics[0], clinician_a)
    _draft, (draft_item,) = await _plan(
        db_session,
        patient,
        clinician_a,
        status=CarePlanStatus.PENDING_REVIEW,
        schedules=[[0, 1, 2, 3, 4, 5, 6]],
    )
    await db_session.commit()
    await _login(client, user.email)

    today = (await client.get("/api/v1/patients/me/today")).json()
    assert today["plan"] is None
    assert today["items"] == []
    assert today["can_log"] is False
    plan = (await client.get("/api/v1/patients/me/plan")).json()
    assert plan["plan"] is None
    assert plan["items"] == []
    # A draft item id is indistinguishable from a missing one.
    response = await client.put(
        f"/api/v1/patients/me/feedback/{draft_item.id}", json={"completion": "FULL"}
    )
    assert response.status_code == 404


async def test_paused_plan_is_visible_but_blocks_logging(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
    clock: list[datetime],
) -> None:
    user, patient = await _patient_user(db_session, clinics[0], clinician_a)
    _plan_row, (item,) = await _plan(
        db_session,
        patient,
        clinician_a,
        status=CarePlanStatus.PAUSED,
        schedules=[[6]],
        # Local today (Sunday 2026-12-06) — the review is due.
        review_date=date(2026, 12, 6),
    )
    await db_session.commit()
    await _login(client, user.email)

    today = (await client.get("/api/v1/patients/me/today")).json()
    assert today["plan"]["status"] == "PAUSED"
    assert today["can_log"] is False
    assert today["review_due"] is True
    assert len(today["items"]) == 1

    response = await client.put(
        f"/api/v1/patients/me/feedback/{item.id}", json={"completion": "FULL"}
    )
    assert response.status_code == 409
    assert response.json()["detail"] == {"code": "plan_paused"}
    count = await db_session.scalar(select(func.count()).select_from(Feedback))
    assert count == 0


# --- Feedback -------------------------------------------------------------------


async def test_feedback_is_one_row_per_item_and_patient_local_day(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
    clock: list[datetime],
) -> None:
    user, patient = await _patient_user(db_session, clinics[0], clinician_a)
    _plan_row, (item,) = await _plan(
        db_session,
        patient,
        clinician_a,
        status=CarePlanStatus.APPROVED,
        schedules=[[0, 1, 2, 3, 4, 5, 6]],
    )
    await db_session.commit()
    await _login(client, user.email)
    url = f"/api/v1/patients/me/feedback/{item.id}"

    first = await client.put(
        url,
        json={
            "completion": "PARTIAL",
            "sets_done": 2,
            "reps_done": 10,
            "difficulty": 4,
            "symptom_response": "WORSE",
            "symptom_onset": "DURING",
            "symptom_duration": "MINUTES",
            "barriers": [{"type": "PAIN"}],
            "note": "Tight at the end.",
        },
    )
    assert first.status_code == 200, first.text
    assert first.json()["date"] == "2026-12-06"  # New York day, not the UTC one

    # A re-log (or a replayed offline draft) updates the same row.
    second = await client.put(url, json={"completion": "FULL", "sets_done": 3, "difficulty": 2})
    assert second.status_code == 200, second.text
    assert second.json()["id"] == first.json()["id"]
    rows = list(
        await db_session.scalars(
            select(Feedback).execution_options(populate_existing=True)
        )
    )
    assert len(rows) == 1
    assert rows[0].completion is FeedbackCompletion.FULL
    assert rows[0].sets_done == 3
    assert rows[0].symptom_response is None
    assert rows[0].barriers == []
    assert rows[0].note is None

    today = (await client.get("/api/v1/patients/me/today")).json()
    assert today["completed_count"] == 1
    assert today["items"][0]["feedback"]["completion"] == "FULL"

    # The next patient-local day gets its own row.
    clock[0] = datetime(2026, 12, 7, 5, 30, tzinfo=UTC)
    third = await client.put(url, json={"completion": "SKIPPED", "barriers": [{"type": "TIME"}]})
    assert third.status_code == 200, third.text
    assert third.json()["date"] == "2026-12-07"
    assert await db_session.scalar(select(func.count()).select_from(Feedback)) == 2

    # Audited with IDs only — never the feedback content.
    audits = list(
        await db_session.scalars(select(AuditLog).where(AuditLog.action == "LOG_FEEDBACK"))
    )
    assert len(audits) == 3
    assert audits[0].payload == {"patientId": str(patient.id), "planItemId": str(item.id)}


async def test_patient_reaches_only_their_own_items(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
    clock: list[datetime],
) -> None:
    user, patient = await _patient_user(db_session, clinics[0], clinician_a)
    _other_user, other = await _patient_user(db_session, clinics[0], clinician_a)
    _theirs, (their_item,) = await _plan(
        db_session, other, clinician_a, status=CarePlanStatus.APPROVED, schedules=[[6]]
    )
    _old, (old_item,) = await _plan(
        db_session, patient, clinician_a, status=CarePlanStatus.ARCHIVED, schedules=[[6]]
    )
    await db_session.commit()
    await _login(client, user.email)

    response = await client.put(
        f"/api/v1/patients/me/feedback/{their_item.id}", json={"completion": "FULL"}
    )
    assert response.status_code == 404
    response = await client.put(
        f"/api/v1/patients/me/feedback/{uuid.uuid4()}", json={"completion": "FULL"}
    )
    assert response.status_code == 404
    # The patient's own superseded plan: a reload prompt, not a silent log.
    response = await client.put(
        f"/api/v1/patients/me/feedback/{old_item.id}", json={"completion": "FULL"}
    )
    assert response.status_code == 409
    assert response.json()["detail"] == {"code": "plan_superseded"}
    assert await db_session.scalar(select(func.count()).select_from(Feedback)) == 0


async def test_staff_cannot_use_patient_endpoints(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinician_a: User,
    clock: list[datetime],
) -> None:
    await db_session.commit()
    await _login(client, clinician_a.email)
    for path in ("/today", "/plan", "/feedback"):
        response = await client.get(f"/api/v1/patients/me{path}")
        assert response.status_code == 403, path
    response = await client.put(
        f"/api/v1/patients/me/feedback/{uuid.uuid4()}", json={"completion": "FULL"}
    )
    assert response.status_code == 403


# --- Plan + History -------------------------------------------------------------


async def test_plan_and_history_views(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
    clock: list[datetime],
) -> None:
    user, patient = await _patient_user(db_session, clinics[0], clinician_a)
    _plan_row, (daily, weekdays) = await _plan(
        db_session,
        patient,
        clinician_a,
        status=CarePlanStatus.APPROVED,
        schedules=[[0, 1, 2, 3, 4, 5, 6], [0, 2, 4]],
        review_date=date(2026, 12, 1),
    )
    for day, item, completion in (
        (date(2026, 12, 6), daily, FeedbackCompletion.FULL),
        (date(2026, 12, 4), daily, FeedbackCompletion.PARTIAL),
        (date(2026, 12, 4), weekdays, FeedbackCompletion.SKIPPED),
        # Outside the 28-day strip, still on the timeline.
        (date(2026, 10, 1), daily, FeedbackCompletion.FULL),
    ):
        db_session.add(
            Feedback(
                plan_item_id=item.id,
                patient_id=patient.id,
                date=day,
                completion=completion,
                barriers=[{"type": "TIME"}] if completion is FeedbackCompletion.SKIPPED else [],
            )
        )
    await db_session.commit()
    await _login(client, user.email)

    plan = (await client.get("/api/v1/patients/me/plan")).json()
    assert plan["review_due"] is True
    assert [entry["id"] for entry in plan["items"]] == [str(daily.id), str(weekdays.id)]
    assert plan["items"][1]["schedule_days"] == [0, 2, 4]

    history = (await client.get("/api/v1/patients/me/feedback")).json()
    assert history["today"] == "2026-12-06"
    assert len(history["days"]) == 28
    assert history["days"][-1] == {"date": "2026-12-06", "full": 1, "partial": 0, "skipped": 0}
    assert history["days"][-3] == {"date": "2026-12-04", "full": 0, "partial": 1, "skipped": 1}
    assert history["days"][0]["date"] == "2026-11-09"
    assert [entry["date"] for entry in history["entries"]] == [
        "2026-12-06",
        "2026-12-04",
        "2026-12-04",
        "2026-10-01",
    ]
    skipped = next(e for e in history["entries"] if e["completion"] == "SKIPPED")
    assert skipped["barriers"] == [{"type": "TIME", "note": None}]
    assert skipped["exercise_name"] == weekdays.exercise_snapshot["name"]


async def test_replayed_log_from_another_day_is_refused(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
    clock: list[datetime],
) -> None:
    """An offline-queued log carries the day it was saved on; the server never
    re-dates it onto a different patient-local day."""
    user, patient = await _patient_user(db_session, clinics[0], clinician_a)
    _plan_row, (item,) = await _plan(
        db_session,
        patient,
        clinician_a,
        status=CarePlanStatus.APPROVED,
        schedules=[[0, 1, 2, 3, 4, 5, 6]],
    )
    await db_session.commit()
    await _login(client, user.email)
    url = f"/api/v1/patients/me/feedback/{item.id}"

    # Saved offline on Saturday (local), replayed on Sunday evening.
    stale = await client.put(url, json={"completion": "FULL", "expected_date": "2026-12-05"})
    assert stale.status_code == 409
    assert stale.json()["detail"] == {"code": "day_changed"}
    assert await db_session.scalar(select(func.count()).select_from(Feedback)) == 0

    # The same local day is accepted (UTC is already Monday, New York is not).
    fresh = await client.put(url, json={"completion": "FULL", "expected_date": "2026-12-06"})
    assert fresh.status_code == 200, fresh.text
    assert fresh.json()["date"] == "2026-12-06"


async def test_sessions_are_recorded_only_within_the_prescription(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
    clock: list[datetime],
) -> None:
    user, patient = await _patient_user(db_session, clinics[0], clinician_a)
    _plan_row, (twice, once) = await _plan(
        db_session,
        patient,
        clinician_a,
        status=CarePlanStatus.APPROVED,
        schedules=[[6], [6]],
    )
    twice.dosage = {**twice.dosage, "sessionsPerDay": 2}
    await db_session.commit()
    await _login(client, user.email)
    twice_url = f"/api/v1/patients/me/feedback/{twice.id}"

    logged = await client.put(twice_url, json={"completion": "FULL", "sessions_done": 2})
    assert logged.status_code == 200, logged.text
    assert logged.json()["sessions_done"] == 2

    too_many = await client.put(twice_url, json={"completion": "FULL", "sessions_done": 3})
    assert too_many.status_code == 422
    assert too_many.json()["detail"] == {"code": "sessions_exceed_prescription", "max": 2}

    # A once-a-day item records no session count at all.
    single = await client.put(
        f"/api/v1/patients/me/feedback/{once.id}", json={"completion": "FULL", "sessions_done": 3}
    )
    assert single.status_code == 200, single.text
    assert single.json()["sessions_done"] is None

    # A skipped day records no sessions.
    skipped = await client.put(twice_url, json={"completion": "SKIPPED", "sessions_done": 2})
    assert skipped.json()["sessions_done"] is None


async def test_inactive_item_on_the_approved_plan_needs_a_reload(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
    clock: list[datetime],
) -> None:
    user, patient = await _patient_user(db_session, clinics[0], clinician_a)
    _plan_row, (item,) = await _plan(
        db_session, patient, clinician_a, status=CarePlanStatus.APPROVED, schedules=[[6]]
    )
    item.is_active = False
    await db_session.commit()
    await _login(client, user.email)

    response = await client.put(
        f"/api/v1/patients/me/feedback/{item.id}", json={"completion": "FULL"}
    )
    assert response.status_code == 409
    assert response.json()["detail"] == {"code": "plan_superseded"}
    # …and it is not offered on Today or the Plan tab either.
    assert (await client.get("/api/v1/patients/me/today")).json()["items"] == []
    assert (await client.get("/api/v1/patients/me/plan")).json()["items"] == []
