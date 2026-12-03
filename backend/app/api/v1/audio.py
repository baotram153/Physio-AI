"""Audio upload route (plan §6.3, §9 task 8).

`POST /api/v1/audio` — multipart audio/* capped at 25MB, enforced by
content-length precheck + a streamed-read cap so no partial writes happen
(plan §5). Keys are unguessable UUIDs; original filenames never become keys.

- `purpose=assessment` — starts the capture: stores the object, creates the
  Transcript + an IN_PROGRESS Assessment, and enqueues the STT job (which
  chains the SOAP-extraction job on success).
- `purpose=prompt` — the Request-changes mic button (plan §6.2): audio for
  STT only; the transcribed text is returned via the job result.
"""

import uuid
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.scope import scoped_patient
from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.deps import caller_clinic_ids, require_role
from app.db.session import get_session
from app.jobs.enqueue import create_job_record, defer_job
from app.models import Assessment, Transcript, User
from app.models.enums import (
    AssessmentStatus,
    JobType,
    TranscriptSource,
    UserRole,
)
from app.schemas.audio import AudioUploadResponse
from app.storage import get_storage
from app.storage.base import new_object_key

router = APIRouter(
    prefix="/audio",
    tags=["audio"],
    dependencies=[Depends(require_role(UserRole.ADMIN, UserRole.CLINICIAN))],
)

_STAFF = (UserRole.ADMIN, UserRole.CLINICIAN)

MAX_AUDIO_BYTES = 25 * 1024 * 1024
_CHUNK = 1024 * 1024

AudioPurpose = Literal["assessment", "prompt"]
AudioSource = Literal["recording", "upload"]


async def _read_capped(file: UploadFile) -> bytes:
    """Streamed read with a hard cap — rejects oversized uploads before any
    write happens (plan §5: clear inline error, no partial writes)."""
    declared = file.size
    if declared is not None and declared > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Audio upload exceeds the 25MB limit",
        )
    chunks: list[bytes] = []
    size = 0
    while True:
        chunk = await file.read(_CHUNK)
        if not chunk:
            break
        size += len(chunk)
        if size > MAX_AUDIO_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Audio upload exceeds the 25MB limit",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("", response_model=AudioUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_audio(
    request: Request,
    file: Annotated[UploadFile, File()],
    purpose: Annotated[AudioPurpose, Form()],
    patient_id: Annotated[uuid.UUID | None, Form()] = None,
    source: Annotated[AudioSource, Form()] = "upload",
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> AudioUploadResponse:
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if not content_type.startswith("audio/"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only audio uploads are accepted",
        )
    data = await _read_capped(file)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Empty audio upload"
        )

    user = staff
    patient = (
        await scoped_patient(session, user, patient_id)
        if patient_id is not None
        else None
    )
    clinic_id = patient.clinic_id if patient is not None else None
    if clinic_id is None:
        clinic_ids = await caller_clinic_ids(session, user)
        clinic_id = clinic_ids[0] if clinic_ids else None

    key = new_object_key("audio")
    storage = get_storage()
    await storage.put_object(key, data, content_type=content_type)

    transcript = Transcript(
        source=TranscriptSource.RECORDING if source == "recording" else TranscriptSource.UPLOAD,
        audio_object_key=key,
        audio_content_type=content_type,
    )
    session.add(transcript)

    assessment: Assessment | None = None
    if purpose == "assessment":
        if patient is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="patient_id is required for assessment audio",
            )
        assessment = Assessment(
            patient_id=patient.id,
            clinician_id=user.id,
            status=AssessmentStatus.IN_PROGRESS,
            transcript_id=None,
        )
        session.add(assessment)

    await session.flush()
    if assessment is not None:
        assessment.transcript_id = transcript.id

    record = create_job_record(
        session,
        job_type=JobType.STT,
        clinic_id=clinic_id,
        assessment_id=assessment.id if assessment is not None else None,
    )
    await record_audit(
        session,
        action="UPLOAD_AUDIO",
        actor_id=user.id,
        actor_role=user.role,
        target_type="transcript",
        target_id=transcript.id,
        payload={
            "purpose": purpose,
            "bytes": len(data),
            "contentType": content_type,
            "patientId": str(patient.id) if patient is not None else None,
        },
        request=request,
        salt=get_settings().session_secret,
    )

    # The enqueue contract (app.jobs.enqueue): the domain change AND the
    # JobRecord become durable BEFORE the task is deferred.
    await session.commit()
    await defer_job(
        "stt",
        job_record_id=str(record.id),
        transcript_id=str(transcript.id),
        include_text=purpose == "prompt",
    )
    return AudioUploadResponse(
        object_key=key,
        transcript_id=transcript.id,
        assessment_id=assessment.id if assessment is not None else None,
        job_id=record.id,
        mock_mode=record.mock_mode,
    )
