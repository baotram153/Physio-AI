"""Shared helpers for the DB-level job tests (plan §10): a fake Storage
port, the queue-drain loop, and user/patient/assessment factories."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models import (
    Assessment,
    Clinic,
    ClinicMember,
    Patient,
    Transcript,
    User,
)
from app.models.enums import (
    AssessmentStatus,
    ClinicMemberRole,
    TranscriptSource,
    UserRole,
)
from app.storage.base import ObjectNotFoundError, StorageError

PASSWORD = "Demo1234!"


class FakeStorage:
    """In-memory Storage port (delete is idempotent, mirroring S3)."""

    def __init__(self, objects: dict[str, bytes] | None = None) -> None:
        self.objects: dict[str, bytes] = dict(objects or {})

    async def put_object(self, key: str, data: bytes, *, content_type: str) -> None:
        self.objects[key] = data

    async def get_object(self, key: str) -> bytes:
        if key not in self.objects:
            raise ObjectNotFoundError(key)
        return self.objects[key]

    async def delete_object(self, key: str) -> None:
        self.objects.pop(key, None)


class ExplodingStorage(FakeStorage):
    async def delete_object(self, key: str) -> None:
        raise StorageError(key.split("/", 1)[0])


async def drain_queue(opened: Any, db_session: AsyncSession) -> None:
    """Run the worker until the queue is drained.

    A retry's scheduled_at is computed from the application clock, which can
    sit microseconds ahead of the DB clock, so a single `wait=False` pass may
    exit before a just-scheduled retry becomes fetchable. Loop until no
    'todo' jobs remain.
    """
    from sqlalchemy import text

    for _ in range(10):
        await opened.run_worker_async(
            wait=False, install_signal_handlers=False, concurrency=1, listen_notify=False
        )
        todo = (
            await db_session.execute(
                text("SELECT count(*) FROM procrastinate_jobs WHERE status = 'todo'")
            )
        ).scalar_one()
        if todo == 0:
            return
    raise AssertionError("queue did not drain after 10 worker passes")


async def make_user(
    db_session: AsyncSession,
    *,
    email: str,
    role: UserRole,
    clinic: Clinic | None = None,
) -> User:
    user = User(email=email, password_hash=hash_password(PASSWORD), role=role, name="Test User")
    db_session.add(user)
    await db_session.flush()
    if clinic is not None:
        db_session.add(
            ClinicMember(clinic_id=clinic.id, user_id=user.id, role=ClinicMemberRole.MEMBER)
        )
        await db_session.flush()
    return user


async def make_verified_assessment_with_audio(
    db_session: AsyncSession,
    *,
    clinic: Clinic,
    clinician: User,
    audio_key: str,
    status: AssessmentStatus = AssessmentStatus.VERIFIED,
    transcript_text: str | None = "Patient reports knee pain descending stairs.",
) -> tuple[Patient, Assessment]:
    patient = Patient(clinic_id=clinic.id, assigned_clinician_id=clinician.id)
    db_session.add(patient)
    await db_session.flush()
    transcript = Transcript(
        source=TranscriptSource.RECORDING,
        audio_object_key=audio_key,
        duration_seconds=92.5,
        text=transcript_text,
    )
    db_session.add(transcript)
    await db_session.flush()
    assessment = Assessment(
        patient_id=patient.id,
        clinician_id=clinician.id,
        status=status,
        transcript_id=transcript.id,
    )
    db_session.add(assessment)
    await db_session.flush()
    return patient, assessment
