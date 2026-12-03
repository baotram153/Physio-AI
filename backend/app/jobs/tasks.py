"""Procrastinate task definitions (plan §4).

Tasks live on a `Blueprint` so every `App` created by `create_procrastinate_app`
(the API's enqueue path and the worker) shares exactly one registry. Task
bodies stay thin: they resolve collaborators (settings, storage, the gateway,
the session factory) from module-level providers so tests can substitute
fakes via monkeypatch, then delegate to the handler plus the JobRecord wiring.

Every AI path branches on `is_mock_mode()` — mock mode passes `None` as the
gateway caller and the handlers resolve from the typed fixtures; the API key
is only ever touched by the API/worker processes (plan §4).
"""

import uuid

from procrastinate import Blueprint, JobContext, RetryStrategy

from app.ai.client import PromptCaller
from app.ai.config import is_mock_mode
from app.ai.generate_plan import run_plan_draft_job
from app.ai.jobs.extract_soap import run_soap_extraction_job
from app.ai.jobs.purge_audio import purge_assessment_audio
from app.ai.jobs.stt import Transcribe, run_stt_job
from app.ai.revise_plan import run_plan_revision_job
from app.core.config import get_settings
from app.db.session import async_session_factory
from app.jobs.wiring import run_tracked_job
from app.storage import get_storage

blueprint = Blueprint()

# Procrastinate retries ONCE on worker error (plan §4): the initial attempt
# runs with job.attempts == 0 and each retry increments it, so a job is
# re-run while attempts < max_attempts — max_attempts=1 → exactly 2 runs.
MAX_RETRY_ATTEMPTS = 1


def _chat_caller_or_none(prompt_name: str) -> PromptCaller | None:
    """The real-mode chat caller bound to a versioned prompt, or None in
    mock mode (handlers resolve from fixtures instead)."""
    settings = get_settings()
    if is_mock_mode(settings):
        return None
    from app.ai.client import get_gateway_client, make_prompt_caller

    return make_prompt_caller(get_gateway_client(), prompt_name)


def _transcribe_or_none() -> Transcribe | None:
    """The real-mode transcription callable, or None in mock mode."""
    settings = get_settings()
    if is_mock_mode(settings):
        return None
    from app.ai.client import get_gateway_client

    return get_gateway_client().transcribe


@blueprint.task(
    name="audio_purge",
    pass_context=True,
    retry=RetryStrategy(max_attempts=MAX_RETRY_ATTEMPTS),
)
async def audio_purge_task(context: JobContext, job_record_id: str, assessment_id: str) -> None:
    settings = get_settings()
    storage = get_storage()
    # job.attempts is 0 on the initial run and N on the (N+1)-th run — i.e.
    # already the "retries so far" number the JobRecord reports.
    attempts = context.job.attempts if context.job else 0
    await run_tracked_job(
        session_factory=async_session_factory,
        job_record_id=uuid.UUID(job_record_id),
        retry_count=attempts,
        final_attempt=attempts >= MAX_RETRY_ATTEMPTS,
        work=lambda session: purge_assessment_audio(
            session,
            storage,
            assessment_id=uuid.UUID(assessment_id),
            audio_auto_delete=settings.audio_auto_delete,
            audit_salt=settings.session_secret,
        ),
    )


@blueprint.task(
    name="stt",
    pass_context=True,
    retry=RetryStrategy(max_attempts=MAX_RETRY_ATTEMPTS),
)
async def stt_task(
    context: JobContext,
    job_record_id: str,
    transcript_id: str,
    include_text: bool = False,
) -> None:
    attempts = context.job.attempts if context.job else 0
    await run_tracked_job(
        session_factory=async_session_factory,
        job_record_id=uuid.UUID(job_record_id),
        retry_count=attempts,
        final_attempt=attempts >= MAX_RETRY_ATTEMPTS,
        work=lambda session: run_stt_job(
            session,
            get_storage(),
            transcript_id=uuid.UUID(transcript_id),
            transcribe=_transcribe_or_none(),
            include_text=include_text,
        ),
    )


@blueprint.task(
    name="soap_extraction",
    pass_context=True,
    retry=RetryStrategy(max_attempts=MAX_RETRY_ATTEMPTS),
)
async def soap_extraction_task(context: JobContext, job_record_id: str, assessment_id: str) -> None:
    attempts = context.job.attempts if context.job else 0
    await run_tracked_job(
        session_factory=async_session_factory,
        job_record_id=uuid.UUID(job_record_id),
        retry_count=attempts,
        final_attempt=attempts >= MAX_RETRY_ATTEMPTS,
        work=lambda session: run_soap_extraction_job(
            session,
            assessment_id=uuid.UUID(assessment_id),
            extract=_chat_caller_or_none("soap_extraction"),
        ),
    )


@blueprint.task(
    name="plan_draft",
    pass_context=True,
    retry=RetryStrategy(max_attempts=MAX_RETRY_ATTEMPTS),
)
async def plan_draft_task(
    context: JobContext, job_record_id: str, patient_id: str, care_plan_id: str
) -> None:
    attempts = context.job.attempts if context.job else 0
    await run_tracked_job(
        session_factory=async_session_factory,
        job_record_id=uuid.UUID(job_record_id),
        retry_count=attempts,
        final_attempt=attempts >= MAX_RETRY_ATTEMPTS,
        work=lambda session: run_plan_draft_job(
            session,
            patient_id=uuid.UUID(patient_id),
            care_plan_id=uuid.UUID(care_plan_id),
            generate=_chat_caller_or_none("plan_draft"),
        ),
    )


@blueprint.task(
    name="plan_revision",
    pass_context=True,
    retry=RetryStrategy(max_attempts=MAX_RETRY_ATTEMPTS),
)
async def plan_revision_task(
    context: JobContext, job_record_id: str, care_plan_id: str, clinician_prompt: str
) -> None:
    attempts = context.job.attempts if context.job else 0
    await run_tracked_job(
        session_factory=async_session_factory,
        job_record_id=uuid.UUID(job_record_id),
        retry_count=attempts,
        final_attempt=attempts >= MAX_RETRY_ATTEMPTS,
        work=lambda session: run_plan_revision_job(
            session,
            care_plan_id=uuid.UUID(care_plan_id),
            clinician_prompt=clinician_prompt,
            revise=_chat_caller_or_none("plan_revision"),
        ),
    )
