"""DB-level tests for the jobs infrastructure (plan §9 task 6 done-when):

- a job round-trips through Procrastinate to `SUCCEEDED` (real queue, real
  migrated test Postgres),
- the audio purge job deletes the storage object, nulls the key, writes the
  audit row, and is a no-op with `AUDIO_AUTO_DELETE=false` (fake storage —
  the injected port),
- `GET /api/v1/jobs/{id}` returns 403 cross-clinic.

Job handlers take injected storage/db ports (plan §10), so the worker's task
module is monkeypatched onto a FakeStorage and a session factory pointed at
the migrated test database.
"""

import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tests.db.helpers import (
    PASSWORD,
    ExplodingStorage,
    FakeStorage,
    drain_queue,
    make_user,
    make_verified_assessment_with_audio,
)

from app.ai.jobs.purge_audio import purge_assessment_audio
from app.db.session import get_session
from app.jobs import tasks as jobs_tasks
from app.main import create_app
from app.models import (
    Assessment,
    AuditLog,
    Clinic,
    JobRecord,
    Patient,
    Transcript,
    User,
)
from app.models.enums import (
    AssessmentStatus,
    JobStatus,
    JobType,
    TranscriptSource,
    UserRole,
)

pytestmark = pytest.mark.db

AUDIT_SALT = "test-salt"

# --- Fixtures -----------------------------------------------------------------


@pytest.fixture
def app(db_session: AsyncSession) -> FastAPI:
    async def _override() -> AsyncIterator[AsyncSession]:
        yield db_session

    application = create_app()
    application.dependency_overrides[get_session] = _override
    return application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


async def _login(client: httpx.AsyncClient, email: str) -> None:
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text


# --- Procrastinate round-trip --------------------------------------------------

async def test_job_round_trips_through_procrastinate_to_succeeded(
    db_session: AsyncSession,
    queue_app: Any,
    worker_session_factory: Any,
    clinics: tuple[Clinic, Clinic],
    clinician_a: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audio_key = f"audio/{uuid.uuid4()}"
    fake_storage = FakeStorage({audio_key: b"raw-bytes"})
    monkeypatch.setattr(jobs_tasks, "get_storage", lambda: fake_storage)

    _, assessment = await make_verified_assessment_with_audio(
        db_session, clinic=clinics[0], clinician=clinician_a, audio_key=audio_key
    )
    record = JobRecord(
        type=JobType.AUDIO_PURGE,
        clinic_id=clinics[0].id,
        assessment_id=assessment.id,
    )
    db_session.add(record)
    await db_session.commit()
    # Capture ids up front: after the worker runs we drop the identity map,
    # and attribute access on expired instances lazy-loads outside async
    # context (MissingGreenlet).
    record_id, assessment_id, transcript_id = (
        record.id,
        assessment.id,
        assessment.transcript_id,
    )

    async with queue_app.open_async() as opened:
        await opened.configure_task("audio_purge").defer_async(
            job_record_id=str(record_id), assessment_id=str(assessment_id)
        )
        await drain_queue(opened, db_session)

    # The worker committed through its own session; drop this session's
    # identity map so the re-read reflects the worker's committed state.
    await db_session.rollback()
    db_session.expire_all()
    row = await db_session.get(JobRecord, record_id)
    assert row is not None
    assert row.status == JobStatus.SUCCEEDED
    assert row.result == {"purged": True}

    transcript = await db_session.get(Transcript, transcript_id)
    assert transcript is not None
    assert transcript.audio_object_key is None
    assert audio_key not in fake_storage.objects

    audit = await db_session.scalar(
        select(AuditLog).where(
            AuditLog.action == "PURGE_AUDIO", AuditLog.target_id == str(assessment_id)
        )
    )
    assert audit is not None


async def test_worker_error_retries_once_then_fails_the_record(
    db_session: AsyncSession,
    queue_app: Any,
    worker_session_factory: Any,
    clinics: tuple[Clinic, Clinic],
    clinician_a: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audio_key = f"audio/{uuid.uuid4()}"
    monkeypatch.setattr(jobs_tasks, "get_storage", lambda: ExplodingStorage())
    # Spy on the executions to assert the retry contract directly:
    # (retry_count, final_attempt) per execution — initial attempt + exactly
    # one retry (plan §4), with FAILED written on the final attempt only.
    calls: list[tuple[int, bool]] = []
    real_run_tracked = jobs_tasks.run_tracked_job

    async def _spied_run_tracked(**kwargs: Any) -> None:
        calls.append((kwargs["retry_count"], kwargs["final_attempt"]))
        await real_run_tracked(**kwargs)

    monkeypatch.setattr(jobs_tasks, "run_tracked_job", _spied_run_tracked)

    _, assessment = await make_verified_assessment_with_audio(
        db_session, clinic=clinics[0], clinician=clinician_a, audio_key=audio_key
    )
    record = JobRecord(
        type=JobType.AUDIO_PURGE,
        clinic_id=clinics[0].id,
        assessment_id=assessment.id,
    )
    db_session.add(record)
    await db_session.commit()
    record_id, assessment_id = record.id, assessment.id

    async with queue_app.open_async() as opened:
        await opened.configure_task("audio_purge").defer_async(
            job_record_id=str(record_id), assessment_id=str(assessment_id)
        )
        await drain_queue(opened, db_session)

    # The worker committed through its own session; drop this session's
    # identity map so the re-read reflects the worker's committed state.
    await db_session.rollback()
    db_session.expire_all()
    row = await db_session.get(JobRecord, record_id)
    assert row is not None
    assert row.status == JobStatus.FAILED
    assert row.error_code == "STORAGE_ERROR"
    # Initial attempt + exactly one retry (plan §4); the first failure must
    # NOT surface the error state (a retry was still pending).
    assert calls == [(0, False), (1, True)]
    assert row.retry_count == 1


# --- Audio purge handler (injected ports, direct calls) -------------------------


async def test_purge_is_noop_when_audio_auto_delete_disabled(
    db_session: AsyncSession,
    clinics: tuple[Clinic, Clinic],
    clinician_a: User,
) -> None:
    audio_key = f"audio/{uuid.uuid4()}"
    fake_storage = FakeStorage({audio_key: b"raw-bytes"})
    _, assessment = await make_verified_assessment_with_audio(
        db_session, clinic=clinics[0], clinician=clinician_a, audio_key=audio_key
    )
    await db_session.commit()

    result = await purge_assessment_audio(
        db_session,
        fake_storage,
        assessment_id=assessment.id,
        audio_auto_delete=False,
        audit_salt=AUDIT_SALT,
    )

    assert result == {"skipped": "audio_auto_delete_disabled"}
    await db_session.rollback()
    transcript = await db_session.get(Transcript, assessment.transcript_id)
    assert transcript is not None
    assert transcript.audio_object_key == audio_key
    assert audio_key in fake_storage.objects
    audits = (
        await db_session.scalars(
            select(AuditLog).where(AuditLog.action == "PURGE_AUDIO")
        )
    ).all()
    assert audits == []


async def test_purge_skips_unverified_assessment(
    db_session: AsyncSession,
    clinics: tuple[Clinic, Clinic],
    clinician_a: User,
) -> None:
    audio_key = f"audio/{uuid.uuid4()}"
    fake_storage = FakeStorage({audio_key: b"raw-bytes"})
    _, assessment = await make_verified_assessment_with_audio(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        audio_key=audio_key,
        status=AssessmentStatus.IN_PROGRESS,
    )
    await db_session.commit()

    result = await purge_assessment_audio(
        db_session,
        fake_storage,
        assessment_id=assessment.id,
        audio_auto_delete=True,
        audit_salt=AUDIT_SALT,
    )

    assert result == {"skipped": "not_verified"}
    await db_session.rollback()
    transcript = await db_session.get(Transcript, assessment.transcript_id)
    assert transcript is not None
    assert transcript.audio_object_key == audio_key


async def test_purge_skips_transcript_without_audio(
    db_session: AsyncSession,
    clinics: tuple[Clinic, Clinic],
    clinician_a: User,
) -> None:
    fake_storage = FakeStorage()
    patient = Patient(clinic_id=clinics[0].id, assigned_clinician_id=clinician_a.id)
    db_session.add(patient)
    await db_session.flush()
    transcript = Transcript(source=TranscriptSource.PASTE, text="pasted")
    db_session.add(transcript)
    await db_session.flush()
    assessment = Assessment(
        patient_id=patient.id,
        clinician_id=clinician_a.id,
        status=AssessmentStatus.VERIFIED,
        transcript_id=transcript.id,
    )
    db_session.add(assessment)
    await db_session.commit()

    result = await purge_assessment_audio(
        db_session,
        fake_storage,
        assessment_id=assessment.id,
        audio_auto_delete=True,
        audit_salt=AUDIT_SALT,
    )
    assert result == {"skipped": "no_audio"}


# --- Polling endpoint RBAC ------------------------------------------------------


async def test_job_polling_returns_403_cross_clinic(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Clinic, Clinic],
    clinician_a: User,
) -> None:
    record = JobRecord(type=JobType.AUDIO_PURGE, clinic_id=clinics[1].id)
    db_session.add(record)
    await db_session.commit()
    await _login(client, clinician_a.email)

    response = await client.get(f"/api/v1/jobs/{record.id}")
    assert response.status_code == 403


async def test_job_polling_same_clinic_returns_the_record(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Clinic, Clinic],
    clinician_a: User,
) -> None:
    record = JobRecord(
        type=JobType.AUDIO_PURGE,
        clinic_id=clinics[0].id,
        status=JobStatus.SUCCEEDED,
        result={"purged": True},
    )
    db_session.add(record)
    await db_session.commit()
    await _login(client, clinician_a.email)

    response = await client.get(f"/api/v1/jobs/{record.id}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == str(record.id)
    assert body["type"] == "AUDIO_PURGE"
    assert body["status"] == "SUCCEEDED"
    assert body["result"] == {"purged": True}


async def test_job_polling_rejects_patient_role(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Clinic, Clinic],
    clinician_a: User,
) -> None:
    patient_user = await make_user(
        db_session,
        email=f"pat-{uuid.uuid4().hex[:6]}@example.com",
        role=UserRole.PATIENT,
    )
    record = JobRecord(type=JobType.AUDIO_PURGE, clinic_id=clinics[0].id)
    db_session.add(record)
    await db_session.commit()
    await _login(client, patient_user.email)

    response = await client.get(f"/api/v1/jobs/{record.id}")
    assert response.status_code == 403


async def test_job_polling_unscoped_record_admin_only(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinics: tuple[Clinic, Clinic],
    clinician_a: User,
) -> None:
    admin = await make_user(
        db_session,
        email=f"adm-{uuid.uuid4().hex[:6]}@example.com",
        role=UserRole.ADMIN,
        clinic=clinics[0],
    )
    record = JobRecord(type=JobType.AUDIO_PURGE, clinic_id=None)
    db_session.add(record)
    await db_session.commit()

    await _login(client, admin.email)
    assert (await client.get(f"/api/v1/jobs/{record.id}")).status_code == 200

    await _login(client, clinician_a.email)
    assert (await client.get(f"/api/v1/jobs/{record.id}")).status_code == 403


async def test_job_polling_unknown_job_returns_404(
    client: httpx.AsyncClient, clinician_a: User
) -> None:
    await _login(client, clinician_a.email)
    response = await client.get(f"/api/v1/jobs/{uuid.uuid4()}")
    assert response.status_code == 404
