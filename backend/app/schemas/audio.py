"""Pydantic v2 response model for the audio upload route (plan §6.3)."""

import uuid

from pydantic import BaseModel


class AudioUploadResponse(BaseModel):
    """`POST /api/v1/audio` — the stored object key (unguessable, never a
    filename), the created transcript, and the STT job to poll. For
    `purpose=assessment` an IN_PROGRESS assessment is created and linked."""

    object_key: str
    transcript_id: uuid.UUID
    assessment_id: uuid.UUID | None = None
    job_id: uuid.UUID
    mock_mode: bool
