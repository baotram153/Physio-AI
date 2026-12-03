"""Pydantic v2 response model for job polling (plan §4, §6.3)."""

import uuid

from pydantic import BaseModel, Field

from app.models.enums import JobStatus, JobType


class JobStatusResponse(BaseModel):
    """`GET /api/v1/jobs/{id}` — the payload the clinician UI polls (2s
    interval, backoff to 10s). `error_code` is a machine code only — no PHI,
    no raw messages; `result` carries the job-type-specific payload once
    `status` is SUCCEEDED."""

    id: uuid.UUID
    type: JobType
    status: JobStatus
    mock_mode: bool
    error_code: str | None = None
    retry_count: int = Field(ge=0)
    result: dict[str, object] | None = None


class JobAcceptedResponse(BaseModel):
    """Response of endpoints that start an async job: the JobRecord id to
    poll plus the single mock-mode flag (plan §4)."""

    job_id: uuid.UUID
    mock_mode: bool
