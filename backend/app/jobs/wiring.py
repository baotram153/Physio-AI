"""JobRecord wiring for Procrastinate tasks (plan §3, §4).

The app-level `JobRecord` row is what the UI polls (`GET /api/v1/jobs/{id}`);
Procrastinate's own queue internals are never exposed. This module is the only
place that transitions a JobRecord on behalf of the worker:

    QUEUED → PROCESSING → SUCCEEDED | FAILED (+ error_code, retry_count)

`work` receives the same AsyncSession the transitions use, so a job's domain
changes and its SUCCEEDED transition commit atomically. A failure rolls the
domain changes back, and re-raises a sanitized `JobExecutionError` so
Procrastinate retries.

Per plan §4 the error state surfaces only once the retry is exhausted: a
non-final failure sends the record back to QUEUED (a retry is pending) and
the FAILED state — with its machine-readable `error_code` (no PHI, no raw
messages) — is written on the final attempt only.
"""

import logging
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.client import AiGatewayError
from app.models import JobRecord
from app.models.enums import JobStatus
from app.services.required_info import RequiredInfoMissingError
from app.storage.base import StorageError

logger = logging.getLogger(__name__)

# Failures are turned into machine codes only — no PHI (plan §3, §4).
_ERROR_CODES: tuple[tuple[type[BaseException], str], ...] = (
    (RequiredInfoMissingError, "REQUIRED_INFO_MISSING"),
    (AiGatewayError, "AI_GATEWAY_ERROR"),
    (StorageError, "STORAGE_ERROR"),
)


class JobExecutionError(Exception):
    """What a failed job re-raises to Procrastinate.

    The message is only an exception class name + machine code. The original
    exception is deliberately NOT chained (`from None`): Procrastinate stores
    the raised traceback in its own jobs table, which is outside the
    "lengths/IDs only" log rule — a future handler message carrying PHI must
    never leak there (plan §3, §4)."""


def error_code_for(exc: BaseException) -> str:
    for exc_type, code in _ERROR_CODES:
        if isinstance(exc, exc_type):
            return code
    return "INTERNAL_ERROR"


Work = Callable[[AsyncSession], Awaitable[dict[str, Any] | None]]


async def run_tracked_job(
    *,
    session_factory: async_sessionmaker[AsyncSession],
    job_record_id: uuid.UUID,
    retry_count: int,
    final_attempt: bool,
    work: Work,
) -> None:
    """Run `work` while transitioning its JobRecord through the states.

    A missing JobRecord is a no-op (logged by ID): enqueue helpers defer the
    Procrastinate task only after the record's transaction committed, so a
    missing record means the request that created it rolled back.

    `final_attempt` (required — the task knows the retry strategy) marks the
    attempt after which Procrastinate will not retry; only then is FAILED
    (and its error_code) written.
    """
    async with session_factory() as session:
        record = await session.get(JobRecord, job_record_id)
        if record is None:
            logger.warning("job record %s not found; nothing to do", job_record_id)
            return

        record.status = JobStatus.PROCESSING
        record.retry_count = retry_count
        await session.commit()

        try:
            result = await work(session)
        except Exception as exc:
            error_code = error_code_for(exc)
            await session.rollback()
            # Re-fetch: rollback expired the instance. The PROCESSING commit
            # is what survives; the terminal state is written below.
            record = await session.get(JobRecord, job_record_id)
            if record is not None:
                if final_attempt or isinstance(exc, RequiredInfoMissingError):
                    # A gate failure is deterministic — always terminal, never
                    # retried (retrying cannot change the missing info).
                    record.status = JobStatus.FAILED
                    record.error_code = error_code
                else:
                    # A retry is pending — the record goes back to QUEUED;
                    # the error card surfaces only when the retry is
                    # exhausted (plan §4).
                    record.status = JobStatus.QUEUED
                    record.error_code = None
                await session.commit()
            logger.warning(
                "job record %s failed; error_code=%s final_attempt=%s",
                job_record_id,
                error_code,
                final_attempt,
            )
            if isinstance(exc, RequiredInfoMissingError):
                # Deterministic failure: no retry, no sanitized re-raise.
                return
            # Sanitized re-raise: no original traceback (see JobExecutionError).
            raise JobExecutionError(f"{type(exc).__name__}:{error_code}") from None

        record.status = JobStatus.SUCCEEDED
        record.error_code = None
        record.result = result if result is not None else {}
        await session.commit()
        logger.info("job record %s succeeded", job_record_id)
