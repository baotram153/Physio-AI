"""JobRecord creation + Procrastinate deferral helpers (plan §4).

Intended pattern for endpoints that start a job (the contract task 8 will
follow):

1. `create_job_record(...)` inside the request's session.
2. `await session.commit()` — the JobRecord AND the domain change that
   triggered the job (e.g. the VERIFIED transition) become durable BEFORE
   anything is deferred. This explicit commit is required: the `get_session`
   dependency commits only when request-scoped dependencies are cleaned up,
   which happens AFTER the response — background tasks included — has been
   sent. Deferring before the record (and the domain change) is visible
   would let a live worker fetch the job, find a missing record or a
   not-yet-VERIFIED assessment, and "succeed" as a no-op.
3. `defer_job(...)` / `defer_audio_purge(...)` — inline right after the
   commit, or from a Starlette BackgroundTask (the record is already durable
   by then; the dependency's later commit is a no-op).

`run_tracked_job` treats a missing record as a logged no-op, so a rolled-back
request can never corrupt state either way: a queue job whose record never
committed simply does nothing.
"""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.config import is_mock_mode
from app.core.config import get_settings
from app.jobs.app import create_procrastinate_app, procrastinate_conninfo
from app.models import JobRecord
from app.models.enums import JobStatus, JobType

# Only AI paths degrade to mocked results (plan §4); non-AI jobs such as the
# audio purge run for real regardless of the LLM gateway configuration.
_AI_JOB_TYPES = frozenset(
    {
        JobType.STT,
        JobType.SOAP_EXTRACTION,
        JobType.PLAN_DRAFT,
        JobType.PLAN_REVISION,
    }
)


def create_job_record(
    session: AsyncSession,
    *,
    job_type: JobType,
    clinic_id: uuid.UUID | None = None,
    assessment_id: uuid.UUID | None = None,
    care_plan_id: uuid.UUID | None = None,
    mock_mode: bool | None = None,
) -> JobRecord:
    """Insert a QUEUED JobRecord (caller flushes/commits). `mock_mode`
    defaults to the AI module's single mock-mode flag — but only for AI job
    types."""
    record = JobRecord(
        type=job_type,
        status=JobStatus.QUEUED,
        mock_mode=(
            mock_mode
            if mock_mode is not None
            else (job_type in _AI_JOB_TYPES and is_mock_mode())
        ),
        clinic_id=clinic_id,
        assessment_id=assessment_id,
        care_plan_id=care_plan_id,
    )
    session.add(record)
    return record


async def defer_job(task_name: str, /, **kwargs: Any) -> int:
    """Defer one Procrastinate task.

    Opens a short-lived connection (lazy pool) per call: simple and
    lifecycle-safe for Phase 1 enqueue volumes; a shared, app-lifespan-owned
    open Procrastinate app is the documented growth path.
    """
    app = create_procrastinate_app(procrastinate_conninfo(get_settings().database_url))
    async with app.open_async() as opened:
        job_id = await opened.configure_task(task_name).defer_async(**kwargs)
    return job_id


async def defer_audio_purge(*, job_record_id: uuid.UUID, assessment_id: uuid.UUID) -> int:
    """Defer the audio purge task triggered by assessment verification
    (plan §4 item 5) once the request transaction has committed."""
    return await defer_job(
        "audio_purge",
        job_record_id=str(job_record_id),
        assessment_id=str(assessment_id),
    )
