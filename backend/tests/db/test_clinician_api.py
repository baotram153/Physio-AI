"""DB-level tests for the clinician-app API surface (plan §9 task 8
done-when):

- verify transitions the assessment to VERIFIED and enqueues the purge job
  (JobRecord + deferred task) when audio exists,
- SOAP edits on a VERIFIED assessment never regress the status,
- audio upload validates type/size and creates the capture chain rows,
- the approval flow archives the previously approved plan in the same
  transaction and defaults the review date to +4 weeks,
- a stale expected_version surfaces the 409 reload prompt,
- the required-info gate blocks draft generation with the missing list,
- request-changes moves the plan to CHANGES_REQUESTED,
- cross-clinic access is a flat 403.

Job deferral is observed via monkeypatched enqueue helpers (the queue
round-trip itself is covered by tests/db/test_jobs.py).
"""

import io
import uuid
from collections.abc import AsyncIterator
from datetime import date, timedelta
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tests.db.helpers import PASSWORD, FakeStorage, make_user

from app.db.session import get_session
from app.main import create_app
from app.models import (
    Assessment,
    AuditLog,
    CarePlan,
    Exercise,
    JobRecord,
    Patient,
    PlanApproval,
    PlanRevision,
    Transcript,
    User,
)
from app.models.enums import (
    AssessmentStatus,
    AuthorType,
    CarePlanStatus,
    ExerciseStatus,
    JobType,
    TranscriptSource,
    UserRole,
)

pytestmark = pytest.mark.db


# --- Fixtures -------------------------------------------------------------------


@pytest.fixture
def app(db_session: AsyncSession) -> FastAPI:
    async def _override() -> AsyncIterator[AsyncSession]:
        yield db_session
        # Mirrors the production get_session dependency: commit at teardown
        # (also on HTTPException — intentional writes such as audit rows
        # persist there too).
        await db_session.commit()

    application = create_app()
    application.dependency_overrides[get_session] = _override
    return application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


@pytest.fixture(autouse=True)
def fake_defers(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[dict[str, Any]]]:
    """Capture every enqueue the endpoints attempt, and force mock mode for
    the JobRecord flag — no queue, no gateway, no storage touched."""
    calls: dict[str, list[dict[str, Any]]] = {"defer_job": [], "defer_audio_purge": []}

    async def _defer_job(task_name: str, /, **kwargs: Any) -> int:
        calls["defer_job"].append({"task": task_name, **kwargs})
        return 0

    async def _defer_audio_purge(**kwargs: Any) -> int:
        # Normalizes like the real defer_audio_purge (str()s its args).
        calls["defer_audio_purge"].append(
            {key: str(value) for key, value in kwargs.items()}
        )
        return 0

    from app.api.v1 import assessments as assessments_api
    from app.api.v1 import audio as audio_api
    from app.api.v1 import care_plans as care_plans_api
    from app.jobs import enqueue as enqueue_module

    for module in (assessments_api, audio_api, care_plans_api):
        monkeypatch.setattr(module, "defer_job", _defer_job)
    monkeypatch.setattr(assessments_api, "defer_audio_purge", _defer_audio_purge)
    monkeypatch.setattr(enqueue_module, "is_mock_mode", lambda *a, **k: True)
    return calls


@pytest.fixture(autouse=True)
def fake_storage(monkeypatch: pytest.MonkeyPatch) -> FakeStorage:
    storage = FakeStorage()
    from app.api.v1 import audio as audio_api

    monkeypatch.setattr(audio_api, "get_storage", lambda: storage)
    return storage


async def _login(client: httpx.AsyncClient, email: str) -> None:
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text


async def _patient(
    db_session: AsyncSession, clinic: Any, clinician: User
) -> Patient:
    patient = Patient(clinic_id=clinic.id, assigned_clinician_id=clinician.id)
    db_session.add(patient)
    await db_session.flush()
    return patient


async def _published_exercise(db_session: AsyncSession, name: str = "Wall sit") -> Exercise:
    exercise = Exercise(
        name=name,
        category="Knee",
        body_regions=["knee"],
        instructions=["Hold."],
        illustration_key="hold_isometric",
        equipment=[],
        precautions=[],
        min_sets=1,
        max_sets=4,
        min_reps=5,
        max_reps=12,
        min_rest_seconds=30,
        max_rest_seconds=120,
        status=ExerciseStatus.PUBLISHED,
        version=1,
    )
    db_session.add(exercise)
    await db_session.flush()
    return exercise


def _item_payload(exercise: Exercise) -> dict[str, Any]:
    return {
        "exercise_id": str(exercise.id),
        "dosage": {"sets": 3, "reps": 10, "rest_seconds": 60},
        "schedule_days": [0, 2, 4],
        "rationale": "Build quad tolerance.",
    }


# --- Audio upload ---------------------------------------------------------------


async def test_audio_upload_creates_capture_chain(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
    fake_defers: dict[str, list[dict[str, Any]]],
) -> None:
    patient = await _patient(db_session, clinics[0], clinician_a)
    await db_session.commit()
    await _login(client, clinician_a.email)

    response = await client.post(
        "/api/v1/audio",
        files={"file": ("consult.webm", io.BytesIO(b"raw-audio"), "audio/webm")},
        data={"purpose": "assessment", "source": "recording", "patient_id": str(patient.id)},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["mock_mode"] is True

    record = await db_session.get(JobRecord, uuid.UUID(body["job_id"]))
    assert record is not None
    assert record.type == JobType.STT
    assert record.mock_mode is True
    assert record.assessment_id == uuid.UUID(body["assessment_id"])

    assessment = await db_session.get(Assessment, uuid.UUID(body["assessment_id"]))
    assert assessment is not None
    assert assessment.status == AssessmentStatus.IN_PROGRESS
    transcript = await db_session.get(Transcript, assessment.transcript_id)
    assert transcript is not None
    assert transcript.source == TranscriptSource.RECORDING
    assert transcript.audio_content_type == "audio/webm"

    assert fake_defers["defer_job"] == [
        {
            "task": "stt",
            "job_record_id": body["job_id"],
            "transcript_id": body["transcript_id"],
            "include_text": False,
        }
    ]


async def test_audio_upload_rejects_non_audio_and_oversized(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    patient = await _patient(db_session, clinics[0], clinician_a)
    await db_session.commit()
    await _login(client, clinician_a.email)

    not_audio = await client.post(
        "/api/v1/audio",
        files={"file": ("notes.txt", io.BytesIO(b"text"), "text/plain")},
        data={"purpose": "assessment", "patient_id": str(patient.id)},
    )
    assert not_audio.status_code == 415

    oversized = await client.post(
        "/api/v1/audio",
        files={"file": ("big.webm", io.BytesIO(b"x" * (25 * 1024 * 1024 + 1)), "audio/webm")},
        data={"purpose": "assessment", "patient_id": str(patient.id)},
    )
    assert oversized.status_code == 413
    # No partial writes: no transcripts or assessments were created.
    assert (await db_session.scalars(select(Transcript))).all() == []
    assert (await db_session.scalars(select(Assessment))).all() == []


# --- Paste capture + verify + purge enqueue ---------------------------------------


async def test_paste_capture_creates_extraction_job(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
    fake_defers: dict[str, list[dict[str, Any]]],
) -> None:
    patient = await _patient(db_session, clinics[0], clinician_a)
    await db_session.commit()
    await _login(client, clinician_a.email)

    response = await client.post(
        "/api/v1/assessments",
        json={"patient_id": str(patient.id), "text": "Patient reports knee pain."},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assessment = await db_session.get(Assessment, uuid.UUID(body["assessment_id"]))
    assert assessment is not None
    assert assessment.status == AssessmentStatus.IN_PROGRESS
    record = await db_session.get(JobRecord, uuid.UUID(body["job_id"]))
    assert record is not None
    assert record.type == JobType.SOAP_EXTRACTION
    assert record.clinic_id == clinics[0].id
    # The JobRecord must link back to the assessment — the polling
    # endpoint's `latest_job` depends on it.
    assert record.assessment_id == assessment.id
    assert fake_defers["defer_job"][0]["task"] == "soap_extraction"
    audit = await db_session.scalar(
        select(AuditLog).where(
            AuditLog.action == "CREATE_ASSESSMENT",
            AuditLog.target_id == str(assessment.id),
        )
    )
    assert audit is not None


async def test_verify_transitions_and_enqueues_purge(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
    fake_defers: dict[str, list[dict[str, Any]]],
) -> None:
    from tests.db.helpers import make_verified_assessment_with_audio

    patient, assessment = await make_verified_assessment_with_audio(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        audio_key="audio/purge-me",
        status=AssessmentStatus.AWAITING_VERIFICATION,
        transcript_text="Knee pain.",
    )
    assessment_id, patient_id, clinician_id = assessment.id, patient.id, clinician_a.id
    await db_session.commit()
    await _login(client, clinician_a.email)

    response = await client.post(f"/api/v1/assessments/{assessment_id}/verify")
    assert response.status_code == 200, response.text

    await db_session.rollback()
    db_session.expire_all()
    refreshed = await db_session.get(Assessment, assessment_id)
    assert refreshed is not None
    assert refreshed.status == AssessmentStatus.VERIFIED
    assert refreshed.verified_by == clinician_id
    assert refreshed.verified_at is not None

    purge = await db_session.scalar(
        select(JobRecord).where(
            JobRecord.assessment_id == assessment_id,
            JobRecord.type == JobType.AUDIO_PURGE,
        )
    )
    assert purge is not None
    assert fake_defers["defer_audio_purge"] == [
        {"job_record_id": str(purge.id), "assessment_id": str(assessment_id)}
    ]
    audit = await db_session.scalar(
        select(AuditLog).where(
            AuditLog.action == "VERIFY_ASSESSMENT",
            AuditLog.target_id == str(assessment_id),
        )
    )
    assert audit is not None
    assert audit.payload["patientId"] == str(patient_id)

    # VERIFIED is terminal: a second verify is a 409, an edit never regresses.
    assert (await client.post(f"/api/v1/assessments/{assessment_id}/verify")).status_code == 409
    edit = await client.put(
        f"/api/v1/assessments/{assessment_id}",
        json={"subjective": {"content": "Edited after verification.", "not_available": False}},
    )
    assert edit.status_code == 200, edit.text
    await db_session.rollback()
    db_session.expire_all()
    refreshed = await db_session.get(Assessment, assessment_id)
    assert refreshed is not None
    assert refreshed.status == AssessmentStatus.VERIFIED
    assert refreshed.subjective["content"] == "Edited after verification."
    assert refreshed.subjective["source"] == "manual"


async def test_soap_edit_resolves_missing_field(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    from tests.db.helpers import make_verified_assessment_with_audio

    _, assessment = await make_verified_assessment_with_audio(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        audio_key=None,
        status=AssessmentStatus.AWAITING_VERIFICATION,
    )
    # Every token shape the producers write: `soap.field`, the bare field name
    # (confidence threshold / manual fallback), and `field.reason` (prompt).
    assessment.missing_fields = [
        "soap.subjective",
        "soap.plan",
        "subjective",
        "plan.dosage_unclear",
        "objective.goniometry",
        "extraction-gap",
    ]
    assessment_id = assessment.id
    await db_session.commit()
    await _login(client, clinician_a.email)

    response = await client.put(
        f"/api/v1/assessments/{assessment_id}",
        json={
            "subjective": {"content": "Filled in.", "not_available": False},
            "plan": {"content": "", "not_available": True},
        },
    )
    assert response.status_code == 200, response.text
    await db_session.rollback()
    db_session.expire_all()
    refreshed = await db_session.get(Assessment, assessment_id)
    assert refreshed is not None
    # Resolved tokens pruned; gaps on unresolved fields and unrelated gaps survive.
    assert refreshed.missing_fields == ["objective.goniometry", "extraction-gap"]
    assert refreshed.plan.get("notAvailable") is True


# --- Care plans --------------------------------------------------------------------


async def _draft_plan(
    db_session: AsyncSession, patient: Patient, clinician: User
) -> CarePlan:
    plan = CarePlan(
        patient_id=patient.id, clinician_id=clinician.id, status=CarePlanStatus.DRAFT
    )
    db_session.add(plan)
    await db_session.flush()
    return plan


async def test_manual_save_writes_clinician_revision(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    patient = await _patient(db_session, clinics[0], clinician_a)
    exercise = await _published_exercise(db_session)
    plan = await _draft_plan(db_session, patient, clinician_a)
    plan_id, clinician_id = plan.id, clinician_a.id
    await db_session.commit()
    await _login(client, clinician_a.email)

    response = await client.put(
        f"/api/v1/care-plans/{plan_id}/items",
        json={"expected_version": 1, "items": [_item_payload(exercise)]},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "PENDING_REVIEW"  # SAVE_ITEMS transition
    assert body["version"] == 2
    assert len(body["items"]) == 1
    assert body["items"][0]["exercise_name"] == "Wall sit"

    revision = await db_session.scalar(
        select(PlanRevision).where(PlanRevision.care_plan_id == plan_id)
    )
    assert revision is not None
    assert revision.author_type == AuthorType.CLINICIAN
    assert revision.author_user_id == clinician_id

    # Optimistic-lock conflict: a stale expected_version is the reload prompt.
    stale = await client.put(
        f"/api/v1/care-plans/{plan_id}/items",
        json={"expected_version": 1, "items": [_item_payload(exercise)]},
    )
    assert stale.status_code == 409
    assert "changed since you loaded it" in stale.json()["detail"]


async def test_gate_blocks_draft_generation(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    patient = await _patient(db_session, clinics[0], clinician_a)
    plan = await _draft_plan(db_session, patient, clinician_a)
    await db_session.commit()
    await _login(client, clinician_a.email)

    response = await client.post(f"/api/v1/care-plans/{plan.id}/draft")
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert detail["code"] == "required_info_missing"
    assert "assessment.verified" in detail["missing"]


async def test_request_changes_moves_plan_state(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
    fake_defers: dict[str, list[dict[str, Any]]],
) -> None:
    patient = await _patient(db_session, clinics[0], clinician_a)
    plan = await _draft_plan(db_session, patient, clinician_a)
    plan.status = CarePlanStatus.PENDING_REVIEW
    plan_id = plan.id
    await db_session.commit()
    await _login(client, clinician_a.email)

    response = await client.post(
        f"/api/v1/care-plans/{plan_id}/revisions",
        json={"prompt": "Make it gentler this week."},
    )
    assert response.status_code == 200, response.text
    await db_session.rollback()
    db_session.expire_all()
    refreshed = await db_session.get(CarePlan, plan_id)
    assert refreshed is not None
    assert refreshed.status == CarePlanStatus.CHANGES_REQUESTED
    record = await db_session.scalar(
        select(JobRecord).where(
            JobRecord.care_plan_id == plan_id, JobRecord.type == JobType.PLAN_REVISION
        )
    )
    assert record is not None
    assert fake_defers["defer_job"][0]["task"] == "plan_revision"
    assert fake_defers["defer_job"][0]["clinician_prompt"] == "Make it gentler this week."


async def test_plan_detail_reports_mock_mode_ai_output(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    """The plan page's mock badge must outlive the job poll: the detail
    reports whether any AI draft/revision for the plan ran in mock mode."""
    patient = await _patient(db_session, clinics[0], clinician_a)
    plan = await _draft_plan(db_session, patient, clinician_a)
    plan_id, clinic_id = plan.id, clinics[0].id
    await db_session.commit()
    await _login(client, clinician_a.email)

    before = await client.get(f"/api/v1/care-plans/{plan_id}")
    assert before.status_code == 200, before.text
    assert before.json()["mock_mode"] is False

    db_session.add(
        JobRecord(
            type=JobType.PLAN_DRAFT,
            mock_mode=True,
            clinic_id=clinic_id,
            care_plan_id=plan_id,
        )
    )
    await db_session.commit()

    after = await client.get(f"/api/v1/care-plans/{plan_id}")
    assert after.json()["mock_mode"] is True


async def test_empty_plan_cannot_be_approved(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    """Saving an empty item list is allowed mid-review, but approving it
    would replace the patient's live program with nothing."""
    patient = await _patient(db_session, clinics[0], clinician_a)
    plan = await _draft_plan(db_session, patient, clinician_a)
    plan_id = plan.id
    await db_session.commit()
    await _login(client, clinician_a.email)

    saved = await client.put(
        f"/api/v1/care-plans/{plan_id}/items",
        json={"expected_version": 1, "items": []},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["status"] == "PENDING_REVIEW"

    response = await client.post(
        f"/api/v1/care-plans/{plan_id}/approve",
        json={"expected_version": saved.json()["version"]},
    )
    assert response.status_code == 422, response.text
    assert response.json()["detail"]["code"] == "empty_plan"
    await db_session.rollback()
    db_session.expire_all()
    refreshed = await db_session.get(CarePlan, plan_id)
    assert refreshed is not None
    assert refreshed.status == CarePlanStatus.PENDING_REVIEW


async def test_approval_flow_supersedes_previous_plan(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    clinician_id = clinician_a.id
    patient = await _patient(db_session, clinics[0], clinician_a)
    exercise = await _published_exercise(db_session)
    await db_session.commit()
    await _login(client, clinician_a.email)

    # Cycle 1: create → manual items → approve (default review date +4 weeks).
    first = (
        await client.post("/api/v1/care-plans", json={"patient_id": str(patient.id)})
    ).json()
    # A duplicate while this plan is under review is rejected…
    duplicate = await client.post(
        "/api/v1/care-plans", json={"patient_id": str(patient.id)}
    )
    assert duplicate.status_code == 409
    saved = (
        await client.put(
            f"/api/v1/care-plans/{first['id']}/items",
            json={"expected_version": 1, "items": [_item_payload(exercise)]},
        )
    ).json()
    approved = (
        await client.post(
            f"/api/v1/care-plans/{first['id']}/approve",
            json={"expected_version": saved["version"]},
        )
    ).json()
    assert approved["status"] == "APPROVED"
    expected_review = date.today() + timedelta(days=28)
    assert date.fromisoformat(approved["review_date"]) == expected_review

    # …but a new cycle alongside the APPROVED plan is allowed (supersede flow).
    second = (
        await client.post("/api/v1/care-plans", json={"patient_id": str(patient.id)})
    ).json()
    saved2 = (
        await client.put(
            f"/api/v1/care-plans/{second['id']}/items",
            json={"expected_version": 1, "items": [_item_payload(exercise)]},
        )
    ).json()

    # Stale expected_version → the concurrent-approval reload prompt.
    conflict = await client.post(
        f"/api/v1/care-plans/{second['id']}/approve",
        json={"expected_version": 99},
    )
    assert conflict.status_code == 409
    assert "changed since you loaded it" in conflict.json()["detail"]

    final = (
        await client.post(
            f"/api/v1/care-plans/{second['id']}/approve",
            json={
                "expected_version": saved2["version"],
                "review_date": "2026-12-31",
            },
        )
    ).json()
    assert final["status"] == "APPROVED"
    assert final["review_date"] == "2026-12-31"

    await db_session.rollback()
    db_session.expire_all()
    first_row = await db_session.get(CarePlan, uuid.UUID(first["id"]))
    assert first_row is not None
    assert first_row.status == CarePlanStatus.ARCHIVED  # superseded, one live plan
    approval = await db_session.scalar(
        select(PlanApproval).where(PlanApproval.care_plan_id == uuid.UUID(second["id"]))
    )
    assert approval is not None
    assert approval.approved_by == clinician_id
    audit = await db_session.scalar(
        select(AuditLog).where(
            AuditLog.action == "APPROVE_PLAN",
            AuditLog.target_id == str(second["id"]),
        )
    )
    assert audit is not None

    # Pause → resume, both audited.
    paused = await client.post(f"/api/v1/care-plans/{second['id']}/pause")
    assert paused.status_code == 200
    assert paused.json()["status"] == "PAUSED"
    resumed = await client.post(f"/api/v1/care-plans/{second['id']}/resume")
    assert resumed.status_code == 200
    assert resumed.json()["status"] == "APPROVED"
    pause_audit = await db_session.scalar(
        select(AuditLog).where(AuditLog.action == "PAUSE_PLAN")
    )
    assert pause_audit is not None


async def test_plan_detail_carries_cumulative_diff(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    patient = await _patient(db_session, clinics[0], clinician_a)
    exercise = await _published_exercise(db_session)
    other = await _published_exercise(db_session, name="Glute bridge")
    plan = await _draft_plan(db_session, patient, clinician_a)
    await db_session.commit()
    await _login(client, clinician_a.email)

    # Revision 1: one exercise.
    await client.put(
        f"/api/v1/care-plans/{plan.id}/items",
        json={"expected_version": 1, "items": [_item_payload(exercise)]},
    )
    # Revision 2: dosage change + a second exercise.
    await client.put(
        f"/api/v1/care-plans/{plan.id}/items",
        json={
            "expected_version": 2,
            "items": [
                {**_item_payload(exercise), "dosage": {"sets": 4, "reps": 12, "rest_seconds": 90}},
                _item_payload(other),
            ],
        },
    )

    detail = (
        await client.get(f"/api/v1/care-plans/{plan.id}")
    ).json()
    assert [r["revision_number"] for r in detail["revisions"]] == [1, 2]
    assert detail["revisions"][1]["diff"]["counts"]["added"] == 1
    # Cumulative diff: revision #1 → current (changed dosage + the addition).
    cumulative = detail["cumulative_diff"]
    assert cumulative is not None
    assert cumulative["counts"]["added"] == 1
    assert cumulative["counts"]["changed"] == 1
    changed = next(c for c in cumulative["items"] if c["change"] == "changed")
    assert changed["exercise_name"] == "Wall sit"


# --- RBAC --------------------------------------------------------------------------


async def test_cross_clinic_access_is_403(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    from tests.db.helpers import make_verified_assessment_with_audio

    # clinician_a is in clinics[0]; the patient belongs to clinics[1].
    outsider = await make_user(
        db_session,
        email=f"cl-b-{uuid.uuid4().hex[:6]}@example.com",
        role=UserRole.CLINICIAN,
        clinic=clinics[1],
    )
    patient = await _patient(db_session, clinics[1], outsider)
    exercise = await _published_exercise(db_session)
    plan = await _draft_plan(db_session, patient, outsider)
    _, assessment = await make_verified_assessment_with_audio(
        db_session,
        clinic=clinics[1],
        clinician=outsider,
        audio_key=None,
        status=AssessmentStatus.AWAITING_VERIFICATION,
    )
    await db_session.commit()
    await _login(client, clinician_a.email)

    assert (
        await client.get(f"/api/v1/assessments/{assessment.id}")
    ).status_code == 403
    assert (
        await client.get(f"/api/v1/care-plans/{plan.id}")
    ).status_code == 403
    assert (
        await client.post(f"/api/v1/assessments/{assessment.id}/verify")
    ).status_code == 403
    assert (
        await client.get(f"/api/v1/feedback?patient_id={patient.id}")
    ).status_code == 403
    assert (
        await client.get(f"/api/v1/audit-logs?patient_id={patient.id}")
    ).status_code == 403
    assert (
        await client.put(
            f"/api/v1/care-plans/{plan.id}/items",
            json={"expected_version": 1, "items": [_item_payload(exercise)]},
        )
    ).status_code == 403


async def test_audit_viewer_requires_patient_scope_for_clinicians(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    await db_session.commit()
    await _login(client, clinician_a.email)
    unscoped = await client.get("/api/v1/audit-logs")
    assert unscoped.status_code == 403

    patient = await _patient(db_session, clinics[0], clinician_a)
    await db_session.commit()
    scoped = await client.get(f"/api/v1/audit-logs?patient_id={patient.id}")
    assert scoped.status_code == 200
    body = scoped.json()
    assert body["total"] >= 0  # rows may be empty; the scope check passed

    admin = await make_user(
        db_session,
        email=f"adm-{uuid.uuid4().hex[:6]}@example.com",
        role=UserRole.ADMIN,
        clinic=clinics[0],
    )
    await db_session.commit()
    await _login(client, admin.email)
    assert (await client.get("/api/v1/audit-logs")).status_code == 200


async def test_dashboard_surfaces_needs_review(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    patient = await _patient(db_session, clinics[0], clinician_a)
    plan = await _draft_plan(db_session, patient, clinician_a)
    plan.status = CarePlanStatus.APPROVED
    plan.review_date = date.today() - timedelta(days=1)  # overdue
    await db_session.commit()
    await _login(client, clinician_a.email)

    response = await client.get("/api/v1/patients/dashboard")
    assert response.status_code == 200, response.text
    entries = [e for e in response.json() if e["id"] == str(patient.id)]
    assert len(entries) == 1
    assert entries[0]["needs_review"] is True
    assert entries[0]["plan_status"] == "APPROVED"


# --- Reflection round 1 additions ------------------------------------------------


async def test_soap_edit_can_clear_pathway_and_stage(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    from tests.db.helpers import make_verified_assessment_with_audio

    from app.models import Pathway, Stage

    _, assessment = await make_verified_assessment_with_audio(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        audio_key=None,
        status=AssessmentStatus.AWAITING_VERIFICATION,
    )
    pathway = Pathway(name=f"p-{uuid.uuid4().hex[:6]}", body_region="knee")
    db_session.add(pathway)
    await db_session.flush()
    stage = Stage(pathway_id=pathway.id, order=1, name="Stage 1")
    db_session.add(stage)
    await db_session.flush()
    assessment.pathway_id = pathway.id
    assessment.pathway_snapshot = {"name": pathway.name, "bodyRegion": "knee"}
    assessment.stage_id = stage.id
    assessment.stage_snapshot = {"name": stage.name, "order": 1}
    assessment_id = assessment.id
    await db_session.commit()
    await _login(client, clinician_a.email)

    response = await client.put(
        f"/api/v1/assessments/{assessment_id}",
        json={"pathway_id": None, "stage_id": None},
    )
    assert response.status_code == 200, response.text
    await db_session.rollback()
    db_session.expire_all()
    refreshed = await db_session.get(Assessment, assessment_id)
    assert refreshed is not None
    assert refreshed.pathway_id is None
    assert refreshed.pathway_snapshot is None
    assert refreshed.stage_id is None
    assert refreshed.stage_snapshot is None


async def test_dashboard_needs_review_includes_paused_plans(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    patient = await _patient(db_session, clinics[0], clinician_a)
    plan = await _draft_plan(db_session, patient, clinician_a)
    plan.status = CarePlanStatus.PAUSED
    plan.review_date = date.today() - timedelta(days=3)
    await db_session.commit()
    await _login(client, clinician_a.email)

    entries = [
        e
        for e in (await client.get("/api/v1/patients/dashboard")).json()
        if e["id"] == str(patient.id)
    ]
    assert len(entries) == 1
    assert entries[0]["needs_review"] is True
    assert entries[0]["plan_status"] == "PAUSED"


async def test_extract_endpoint_rejects_non_in_progress(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Any, Any],
    clinician_a: User,
) -> None:
    """The endpoint mirrors the job's IN_PROGRESS guard — enqueueing
    extraction on anything else is a 409, not a silent no-op."""
    from tests.db.helpers import make_verified_assessment_with_audio

    _, assessment = await make_verified_assessment_with_audio(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        audio_key=None,
        status=AssessmentStatus.AWAITING_VERIFICATION,
    )
    await db_session.commit()
    await _login(client, clinician_a.email)

    response = await client.post(f"/api/v1/assessments/{assessment.id}/extract")
    assert response.status_code == 409
