"""Assessment routes (plan §6.3, §9 task 8).

Capture (recording/upload via `POST /audio`, paste via `POST /assessments`)
creates the assessment IN_PROGRESS; the extraction pipeline moves it to
AWAITING_VERIFICATION; the clinician **Verify** action (here) transitions it
to terminal VERIFIED, is audited, and enqueues the audio purge job when raw
audio exists (plan §3 state machine).

SOAP edits via PUT are allowed at any status — VERIFIED never regresses and
the edit is audited as EDIT_ASSESSMENT (plan §5).
"""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.scope import scoped_assessment, scoped_patient
from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.deps import require_role
from app.db.session import get_session
from app.jobs.enqueue import create_job_record, defer_audio_purge, defer_job
from app.models import Assessment, JobRecord, Pathway, Stage, Transcript, User
from app.models.enums import (
    AssessmentStatus,
    JobType,
    TranscriptSource,
    UserRole,
)
from app.schemas.assessment import (
    AssessmentCreated,
    AssessmentCreateRequest,
    AssessmentDetail,
    AssessmentSummary,
    AssessmentUpdateRequest,
    JobSnapshot,
    SoapFieldInput,
    TranscriptPublic,
)
from app.schemas.job import JobAcceptedResponse
from app.services.required_info import soap_field_is_resolved

manage_router = APIRouter(
    prefix="/assessments",
    tags=["assessments"],
    dependencies=[Depends(require_role(UserRole.ADMIN, UserRole.CLINICIAN))],
)

_STAFF = (UserRole.ADMIN, UserRole.CLINICIAN)

_SOAP_FIELDS = ("subjective", "objective", "assessment", "plan")


def _soap_field(assessment: Assessment, name: str) -> dict[str, object]:
    value = getattr(assessment, name)
    return dict(value) if isinstance(value, dict) else {}


def _transcript_public(transcript: Transcript) -> TranscriptPublic:
    return TranscriptPublic(
        id=transcript.id,
        source=transcript.source,
        duration_seconds=transcript.duration_seconds,
        text=transcript.text,
        has_audio=transcript.audio_object_key is not None,
    )


def _summary(
    assessment: Assessment, pathway_name: str | None, stage_name: str | None
) -> AssessmentSummary:
    return AssessmentSummary(
        id=assessment.id,
        patient_id=assessment.patient_id,
        clinician_id=assessment.clinician_id,
        status=assessment.status,
        pathway_name=pathway_name,
        stage_name=stage_name,
        missing_fields=list(assessment.missing_fields),
        created_at=assessment.created_at,
    )


def _snapshot_label(snapshot: object) -> str | None:
    if isinstance(snapshot, dict):
        name = snapshot.get("name")
        if isinstance(name, str):
            return name
    return None


async def _detail(session: AsyncSession, assessment: Assessment) -> AssessmentDetail:
    # Mutating endpoints changed `assessment`. Flush first (a plain refresh
    # would discard un-flushed dirty state), then refresh explicitly — the
    # UPDATE's server-onupdate column cannot be lazy-loaded in async context.
    await session.flush()
    await session.refresh(assessment)
    transcript = (
        await session.get(Transcript, assessment.transcript_id)
        if assessment.transcript_id
        else None
    )
    latest_job_row = await session.scalar(
        select(JobRecord)
        .where(JobRecord.assessment_id == assessment.id)
        .order_by(JobRecord.created_at.desc(), JobRecord.id)
        .limit(1)
    )
    latest_job = (
        JobSnapshot(
            id=latest_job_row.id,
            type=latest_job_row.type,
            status=latest_job_row.status,
            mock_mode=latest_job_row.mock_mode,
            error_code=latest_job_row.error_code,
        )
        if latest_job_row is not None
        else None
    )
    pathway_name: str | None = None
    stage_name: str | None = None
    if assessment.pathway_id is not None:
        pathway = await session.get(Pathway, assessment.pathway_id)
        pathway_name = pathway.name if pathway is not None else None
    if pathway_name is None:
        pathway_name = _snapshot_label(assessment.pathway_snapshot)
    if assessment.stage_id is not None:
        stage = await session.get(Stage, assessment.stage_id)
        stage_name = stage.name if stage is not None else None
    if stage_name is None:
        stage_name = _snapshot_label(assessment.stage_snapshot)

    return AssessmentDetail(
        **_summary(assessment, pathway_name, stage_name).model_dump(),
        transcript=(
            _transcript_public(transcript) if transcript is not None else None
        ),
        latest_job=latest_job,
        subjective=_soap_field(assessment, "subjective"),
        objective=_soap_field(assessment, "objective"),
        assessment=_soap_field(assessment, "assessment"),
        plan=_soap_field(assessment, "plan"),
        restrictions=[dict(item) for item in assessment.restrictions],
        pathway_id=assessment.pathway_id,
        stage_id=assessment.stage_id,
        extraction_meta=assessment.extraction_meta,
        verified_at=assessment.verified_at,
        verified_by=assessment.verified_by,
    )


def _manual_soap(edit: SoapFieldInput) -> dict[str, object]:
    """Manual provenance overwrites AI extraction (plan §6.2 SOAP editor)."""
    if edit.not_available:
        return {
            "content": "",
            "notAvailable": True,
            "source": "manual",
            "confidence": 1.0,
            "needsManualInput": False,
        }
    return {
        "content": edit.content,
        "source": "manual",
        "confidence": 1.0,
        "needsManualInput": False,
    }


def _prune_resolved(assessment: Assessment) -> None:
    """Drop clarification tokens whose fields the edit just resolved — the
    remaining gaps stay listed for the SOAP editor banner.

    Producers write three token shapes for a SOAP field: the bare name
    (`objective` — confidence threshold / manual fallback), `field.reason`
    (`objective.goniometry` — the extraction prompt), and `soap.field`. A
    token is resolved when the SOAP field it names now has content or the
    explicit not-available marker."""
    resolved = {
        name
        for name in _SOAP_FIELDS
        if soap_field_is_resolved(getattr(assessment, name))
    }

    def _soap_field_of(token: str) -> str:
        parts = token.split(".")
        if len(parts) > 1 and parts[0] == "soap":
            return parts[1]
        return parts[0]

    assessment.missing_fields = [
        token
        for token in assessment.missing_fields
        if _soap_field_of(token) not in resolved
    ]


# --- Capture (paste) + reads ----------------------------------------------------


@manage_router.post("", response_model=AssessmentCreated, status_code=status.HTTP_201_CREATED)
async def create_assessment(
    payload: AssessmentCreateRequest,
    request: Request,
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> AssessmentCreated:
    """The paste capture flow: transcript text pasted directly — no audio,
    no STT; extraction runs immediately (plan §6.2)."""
    user = staff
    patient = await scoped_patient(session, user, payload.patient_id)

    transcript = Transcript(source=TranscriptSource.PASTE, text=payload.text)
    session.add(transcript)
    await session.flush()

    assessment = Assessment(
        patient_id=patient.id,
        clinician_id=user.id,
        status=AssessmentStatus.IN_PROGRESS,
        transcript_id=transcript.id,
    )
    session.add(assessment)
    # Flush BEFORE building the audit row and JobRecord: the PK (and the
    # transcript link above) only exist once the INSERT has been flushed.
    await session.flush()
    await record_audit(
        session,
        action="CREATE_ASSESSMENT",
        actor_id=user.id,
        actor_role=user.role,
        target_type="assessment",
        target_id=assessment.id,
        payload={"patientId": str(patient.id), "source": "paste"},
        request=request,
        salt=get_settings().session_secret,
    )

    record = create_job_record(
        session,
        job_type=JobType.SOAP_EXTRACTION,
        clinic_id=patient.clinic_id,
        assessment_id=assessment.id,
    )
    # The enqueue contract (app.jobs.enqueue): durable before deferred.
    await session.commit()
    await defer_job(
        "soap_extraction",
        job_record_id=str(record.id),
        assessment_id=str(assessment.id),
    )
    return AssessmentCreated(
        assessment_id=assessment.id,
        job_id=record.id,
        mock_mode=record.mock_mode,
    )


@manage_router.get("", response_model=list[AssessmentSummary])
async def list_assessments(
    patient_id: uuid.UUID = Query(),
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> list[AssessmentSummary]:
    user = staff
    patient = await scoped_patient(session, user, patient_id)
    rows = list(
        await session.scalars(
            select(Assessment)
            .where(Assessment.patient_id == patient.id)
            .order_by(Assessment.created_at.desc())
        )
    )
    summaries: list[AssessmentSummary] = []
    for assessment in rows:
        pathway_name = None
        stage_name = None
        if assessment.pathway_id is not None:
            pathway = await session.get(Pathway, assessment.pathway_id)
            pathway_name = pathway.name if pathway is not None else None
        if assessment.stage_id is not None:
            stage = await session.get(Stage, assessment.stage_id)
            stage_name = stage.name if stage is not None else None
        summaries.append(_summary(assessment, pathway_name, stage_name))
    return summaries


@manage_router.get("/{assessment_id}", response_model=AssessmentDetail)
async def get_assessment(
    assessment_id: uuid.UUID,
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> AssessmentDetail:
    user = staff
    assessment, _patient = await scoped_assessment(session, user, assessment_id)
    return await _detail(session, assessment)


# --- SOAP editor save -----------------------------------------------------------


@manage_router.put("/{assessment_id}", response_model=AssessmentDetail)
async def update_assessment(
    assessment_id: uuid.UUID,
    payload: AssessmentUpdateRequest,
    request: Request,
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> AssessmentDetail:
    """Partial SOAP-editor save. VERIFIED never regresses; the edit is
    audited as EDIT_ASSESSMENT (plan §5)."""
    user = staff
    assessment, patient = await scoped_assessment(session, user, assessment_id)

    edited: list[str] = []
    for name, edit in (
        ("subjective", payload.subjective),
        ("objective", payload.objective),
        ("assessment", payload.assessment),
        ("plan", payload.plan),
    ):
        if edit is not None:
            setattr(assessment, name, _manual_soap(edit))
            edited.append(name)

    if payload.restrictions is not None:
        assessment.restrictions = [
            item.model_dump() for item in payload.restrictions
        ]
        edited.append("restrictions")

    # Field-presence semantics: an explicitly-sent null clears the taxonomy
    # ref; an absent field is left untouched (plan §6.2 SOAP editor).
    if "pathway_id" in payload.model_fields_set:
        if payload.pathway_id is None:
            # Clearing the pathway orphans its stages — clear them too.
            assessment.pathway_id = None
            assessment.pathway_snapshot = None
            assessment.stage_id = None
            assessment.stage_snapshot = None
            edited.append("pathway")
        else:
            pathway = await session.get(Pathway, payload.pathway_id)
            if pathway is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Pathway not found"
                )
            assessment.pathway_id = pathway.id
            assessment.pathway_snapshot = {
                "name": pathway.name,
                "bodyRegion": pathway.body_region,
            }
            edited.append("pathway")
    if "stage_id" in payload.model_fields_set:
        if payload.stage_id is None:
            assessment.stage_id = None
            assessment.stage_snapshot = None
            edited.append("stage")
        else:
            stage = await session.get(Stage, payload.stage_id)
            if stage is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Stage not found"
                )
            # A stage is only meaningful within its pathway — reject an
            # incoherent (pathway-less or cross-pathway) selection.
            effective_pathway_id = (
                payload.pathway_id
                if "pathway_id" in payload.model_fields_set
                else assessment.pathway_id
            )
            if effective_pathway_id != stage.pathway_id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Stage does not belong to the selected pathway",
                )
            assessment.stage_id = stage.id
            assessment.stage_snapshot = {"name": stage.name, "order": stage.order}
            edited.append("stage")

    if edited:
        _prune_resolved(assessment)
        await record_audit(
            session,
            action="EDIT_ASSESSMENT",
            actor_id=user.id,
            actor_role=user.role,
            target_type="assessment",
            target_id=assessment.id,
            payload={"patientId": str(patient.id), "fields": sorted(edited)},
            request=request,
            salt=get_settings().session_secret,
        )
    return await _detail(session, assessment)


# --- Job triggers ----------------------------------------------------------------


@manage_router.post("/{assessment_id}/extract", response_model=JobAcceptedResponse)
async def extract_assessment(
    assessment_id: uuid.UUID,
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> JobAcceptedResponse:
    """(Re)enqueue the SOAP-extraction job — the retry path for a failed
    job, and the manual-continue path after an STT failure (the extraction
    job degrades to the all-fields-manual fallback, plan §5)."""
    user = staff
    assessment, patient = await scoped_assessment(session, user, assessment_id)
    if assessment.status is not AssessmentStatus.IN_PROGRESS:
        # Mirrors the job's guard: extraction only writes IN_PROGRESS
        # assessments, so enqueueing anything else would be a silent no-op.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Extraction can only run while the assessment is in progress",
        )
    if not assessment.transcript_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Assessment has no transcript"
        )
    record = create_job_record(
        session,
        job_type=JobType.SOAP_EXTRACTION,
        clinic_id=patient.clinic_id,
        assessment_id=assessment.id,
    )
    await session.commit()
    await defer_job(
        "soap_extraction",
        job_record_id=str(record.id),
        assessment_id=str(assessment.id),
    )
    return JobAcceptedResponse(job_id=record.id, mock_mode=record.mock_mode)


@manage_router.post("/{assessment_id}/verify", response_model=AssessmentDetail)
async def verify_assessment(
    assessment_id: uuid.UUID,
    request: Request,
    staff: User = Depends(require_role(*_STAFF)),
    session: AsyncSession = Depends(get_session),
) -> AssessmentDetail:
    """The clinician Verify action (plan §3): AWAITING_VERIFICATION →
    terminal VERIFIED, audited, and the audio purge job enqueued when raw
    audio still exists (plan §4 item 5)."""
    user = staff
    assessment, patient = await scoped_assessment(session, user, assessment_id)
    if assessment.status is AssessmentStatus.VERIFIED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Assessment already verified"
        )
    if assessment.status is not AssessmentStatus.AWAITING_VERIFICATION:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Assessment is not awaiting verification",
        )

    assessment.status = AssessmentStatus.VERIFIED
    assessment.verified_at = datetime.now(UTC)
    assessment.verified_by = user.id

    await record_audit(
        session,
        action="VERIFY_ASSESSMENT",
        actor_id=user.id,
        actor_role=user.role,
        target_type="assessment",
        target_id=assessment.id,
        payload={"patientId": str(patient.id)},
        request=request,
        salt=get_settings().session_secret,
    )

    purge_record = None
    if assessment.transcript_id is not None:
        transcript = await session.get(Transcript, assessment.transcript_id)
        if transcript is not None and transcript.audio_object_key:
            purge_record = create_job_record(
                session,
                job_type=JobType.AUDIO_PURGE,
                clinic_id=patient.clinic_id,
                assessment_id=assessment.id,
            )

    # The enqueue contract: the VERIFIED transition, its audit row, and the
    # purge JobRecord commit together — BEFORE the purge task is deferred.
    await session.commit()
    if purge_record is not None:
        await defer_audio_purge(
            job_record_id=purge_record.id, assessment_id=assessment.id
        )
    return await _detail(session, assessment)
