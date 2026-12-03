"""Pydantic v2 request/response models for assessments (plan §6.3, §9 task 8)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import (
    AssessmentStatus,
    JobStatus,
    JobType,
    TranscriptSource,
)

# --- Requests ------------------------------------------------------------------


class AssessmentCreateRequest(BaseModel):
    """The paste capture flow (plan §6.2): transcript text pasted directly —
    no audio, no STT; the extraction job runs straight away."""

    patient_id: uuid.UUID
    text: str = Field(min_length=1, max_length=100_000)


class SoapFieldInput(BaseModel):
    """One SOAP field as edited by the clinician. `not_available` sets the
    explicit not-available marker the required-info gate honours (plan §4)."""

    content: str = Field(default="", max_length=20_000)
    not_available: bool = False


class RestrictionInput(BaseModel):
    kind: str = Field(min_length=1, max_length=100)
    detail: str | None = Field(default=None, max_length=500)


class AssessmentUpdateRequest(BaseModel):
    """Partial SOAP-editor save. `None` fields are left untouched; a provided
    field is overwritten with manual provenance. VERIFIED is terminal — a
    later edit is allowed and audited but never regresses the status."""

    subjective: SoapFieldInput | None = None
    objective: SoapFieldInput | None = None
    assessment: SoapFieldInput | None = None
    plan: SoapFieldInput | None = None
    # Replaces the whole restriction list when provided; [{"kind": "none"}]
    # is the explicit no-restrictions marker.
    restrictions: list[RestrictionInput] | None = None
    pathway_id: uuid.UUID | None = None
    stage_id: uuid.UUID | None = None


AudioPurpose = Literal["assessment", "prompt"]
AudioSource = Literal["recording", "upload"]


class AudioUploadRequest(BaseModel):
    """Metadata carried alongside the multipart file (FastAPI form fields —
    the model documents the contract; the route reads the form directly)."""

    purpose: AudioPurpose
    patient_id: uuid.UUID | None = None
    source: AudioSource = "upload"


# --- Responses -----------------------------------------------------------------


class TranscriptPublic(BaseModel):
    id: uuid.UUID
    source: TranscriptSource
    duration_seconds: float | None = None
    text: str | None = None
    # False once the raw audio object has been purged (always false for PASTE).
    has_audio: bool


class AssessmentSummary(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    clinician_id: uuid.UUID
    status: AssessmentStatus
    pathway_name: str | None = None
    stage_name: str | None = None
    missing_fields: list[str]
    created_at: datetime


class JobSnapshot(BaseModel):
    """The assessment's most recent JobRecord — what the processing state
    renders and polls (queue internals never exposed, plan §3)."""

    id: uuid.UUID
    type: JobType
    status: JobStatus
    mock_mode: bool
    error_code: str | None = None


class AssessmentDetail(AssessmentSummary):
    """The full assessment for the SOAP editor. The SOAP JSONB blobs keep
    their stored camelCase convention ({content, source, confidence,
    needsManualInput}) — the generated TS types mirror it."""

    transcript: TranscriptPublic | None = None
    latest_job: JobSnapshot | None = None
    subjective: dict[str, object]
    objective: dict[str, object]
    assessment: dict[str, object]
    plan: dict[str, object]
    restrictions: list[dict[str, object]]
    pathway_id: uuid.UUID | None = None
    stage_id: uuid.UUID | None = None
    extraction_meta: dict[str, object] | None = None
    verified_at: datetime | None = None
    verified_by: uuid.UUID | None = None


class AssessmentCreated(BaseModel):
    """Response of the paste-creation route: the new assessment plus the
    extraction job the UI polls."""

    assessment_id: uuid.UUID
    job_id: uuid.UUID
    mock_mode: bool
