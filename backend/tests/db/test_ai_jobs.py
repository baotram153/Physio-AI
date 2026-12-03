"""DB-level tests for the AI module (plan §9 task 7 done-when: all four AI
paths work in mock mode; generation is blocked by the required-info gate;
post-validation rejects non-PUBLISHED exercise IDs).

Runs against the migrated test Postgres through the real Procrastinate queue
(mock mode forced regardless of the dev environment, so no gateway key is
ever contacted), with the seeded-shape catalogue rows built here.
"""

import uuid
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tests.db.helpers import (
    FakeStorage,
    drain_queue,
    make_verified_assessment_with_audio,
)

from app.jobs import tasks as jobs_tasks
from app.models import (
    Assessment,
    CarePlan,
    Exercise,
    JobRecord,
    Pathway,
    PlanItem,
    PlanRevision,
    Stage,
    Transcript,
)
from app.models.enums import (
    AssessmentStatus,
    CarePlanStatus,
    ExerciseStatus,
    JobStatus,
    JobType,
    TaxonomyStatus,
    TranscriptSource,
)

pytestmark = pytest.mark.db

CLINICIAN_PROMPT = "Reduce the quad dosage and add an isometric hold."


@pytest.fixture(autouse=True)
def force_mock_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mock mode regardless of the dev environment's key configuration, and
    without the deliberate 1.5s mock delay (its presence is unit-tested via
    app.ai.config; the sleep would only slow this suite)."""
    monkeypatch.setattr(jobs_tasks, "is_mock_mode", lambda settings=None: True)
    from app.ai import config as ai_config

    async def _no_delay() -> None:
        return None

    for module_name in ("stt", "extract_soap"):
        monkeypatch.setattr(
            f"app.ai.jobs.{module_name}.mock_job_delay", _no_delay, raising=False
        )
    monkeypatch.setattr("app.ai.generate_plan.mock_job_delay", _no_delay)
    monkeypatch.setattr("app.ai.revise_plan.mock_job_delay", _no_delay)
    assert ai_config.MOCK_DELAY_SECONDS == 1.5


async def _exercise(
    db_session: AsyncSession,
    *,
    name: str,
    status: ExerciseStatus = ExerciseStatus.PUBLISHED,
    max_reps: int = 10,
    max_sets: int = 4,
) -> Exercise:
    exercise = Exercise(
        name=name,
        category="Knee",
        body_regions=["knee"],
        instructions=["Do the thing."],
        illustration_key="hinge",
        equipment=[],
        precautions=["Stop on pain."],
        min_sets=1,
        max_sets=max_sets,
        min_reps=5,
        max_reps=max_reps,
        min_rest_seconds=30,
        max_rest_seconds=120,
        status=status,
        version=1,
    )
    db_session.add(exercise)
    await db_session.flush()
    return exercise


async def _complete_verified_assessment(
    db_session: AsyncSession,
    *,
    clinic,
    clinician,
    transcript_text: str,
) -> tuple[Any, Any]:
    """A patient + VERIFIED assessment that passes the required-info gate."""
    patient, assessment = await make_verified_assessment_with_audio(
        db_session, clinic=clinic, clinician=clinician, audio_key="audio/none"
    )
    pathway = Pathway(
        name=f"pfp-{uuid.uuid4().hex[:6]}",
        body_region="knee",
        description="Patellofemoral pain",
        status=TaxonomyStatus.PUBLISHED,
    )
    db_session.add(pathway)
    await db_session.flush()
    stage = Stage(
        pathway_id=pathway.id,
        order=1,
        name="Stage 2",
        milestone_description="Progressive loading",
        status=TaxonomyStatus.PUBLISHED,
    )
    db_session.add(stage)
    await db_session.flush()

    assessment.pathway_id = pathway.id
    assessment.stage_id = stage.id
    assessment.restrictions = [{"kind": "knee_flexion_load"}]
    assessment.subjective = {"content": "Knee pain on stairs.", "source": "ai"}
    assessment.assessment = {"content": "PF irritation.", "source": "ai"}
    assessment.plan = {"content": "Quad strengthening.", "source": "ai"}
    await db_session.flush()
    return patient, assessment


async def _defer(queue_app: Any, task_name: str, job_record_id: Any, **kwargs: Any) -> None:
    async with queue_app.open_async() as opened:
        await opened.configure_task(task_name).defer_async(
            job_record_id=str(job_record_id), **kwargs
        )


# --- Draft generation -----------------------------------------------------------


async def test_plan_draft_round_trip_in_mock_mode(
    db_session: AsyncSession,
    queue_app: Any,
    worker_session_factory: Any,
    clinics: Any,
    clinician_a: Any,
) -> None:
    published_a_id = (await _exercise(db_session, name="Published A")).id
    published_b_id = (await _exercise(db_session, name="Published B")).id
    published_c_id = (await _exercise(db_session, name="Published C")).id
    await _exercise(db_session, name="Draft exercise", status=ExerciseStatus.DRAFT)

    patient, assessment = await _complete_verified_assessment(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        transcript_text="Knee pain descending stairs.",
    )
    care_plan = CarePlan(
        patient_id=patient.id,
        clinician_id=clinician_a.id,
        status=CarePlanStatus.DRAFT,
    )
    db_session.add(care_plan)
    await db_session.flush()
    care_plan_id, record = care_plan.id, JobRecord(
        type=JobType.PLAN_DRAFT,
        mock_mode=True,
        clinic_id=clinics[0].id,
        assessment_id=assessment.id,
        care_plan_id=care_plan.id,
    )
    db_session.add(record)
    await db_session.commit()
    record_id, patient_id = record.id, patient.id

    await _defer(
        queue_app,
        "plan_draft",
        record_id,
        patient_id=str(patient_id),
        care_plan_id=str(care_plan_id),
    )
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    row = await db_session.get(JobRecord, record_id)
    assert row is not None
    assert row.status == JobStatus.SUCCEEDED
    # The mock-mode badge source: the record and the result payload.
    assert row.mock_mode is True
    assert row.result is not None and row.result["mock"] is True

    items = list(
        await db_session.scalars(
            select(PlanItem).where(PlanItem.care_plan_id == care_plan_id).order_by(PlanItem.order)
        )
    )
    assert len(items) == 3  # fixture draft has 3 items; 4 published available
    exercise_ids = {item.exercise_id for item in items}
    assert exercise_ids <= {published_a_id, published_b_id, published_c_id}
    # Post-validation: the DRAFT exercise never enters the plan.
    draft_id = await _exercise_id_by_name(db_session, "Draft exercise")
    assert draft_id not in exercise_ids
    # Dosage clamped to the catalogue bounds (fixture proposes reps=12/15,
    # catalogue max is 10).
    assert all(item.dosage["reps"] <= 10 for item in items)
    # The snapshot rule: revision #1 written with AI authorship.
    revision = await db_session.scalar(
        select(PlanRevision).where(PlanRevision.care_plan_id == care_plan_id)
    )
    assert revision is not None
    assert revision.revision_number == 1
    assert revision.author_type.value == "AI"
    assert len(revision.snapshot) == 3
    # Violations flagged for clinician review.
    assert row.result is not None
    kinds = [v["kind"] for v in row.result["violations"]]
    assert "dosage_clamped" in kinds


async def _exercise_id_by_name(db_session: AsyncSession, name: str) -> Any:
    return await db_session.scalar(select(Exercise.id).where(Exercise.name == name))


async def test_plan_draft_blocked_by_required_info_gate(
    db_session: AsyncSession,
    queue_app: Any,
    worker_session_factory: Any,
    clinics: Any,
    clinician_a: Any,
) -> None:
    await _exercise(db_session, name="Published A")

    patient, assessment = await make_verified_assessment_with_audio(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        audio_key="audio/none",
    )
    # Gate gaps: no pathway/stage/restrictions/SOAP content.
    patient.missing_fields = ["goals"]
    care_plan = CarePlan(
        patient_id=patient.id,
        clinician_id=clinician_a.id,
        status=CarePlanStatus.DRAFT,
    )
    db_session.add(care_plan)
    await db_session.flush()
    care_plan_id = care_plan.id
    record = JobRecord(
        type=JobType.PLAN_DRAFT,
        mock_mode=True,
        clinic_id=clinics[0].id,
        assessment_id=assessment.id,
        care_plan_id=care_plan_id,
    )
    db_session.add(record)
    await db_session.commit()
    record_id, patient_id = record.id, patient.id

    await _defer(
        queue_app,
        "plan_draft",
        record_id,
        patient_id=str(patient_id),
        care_plan_id=str(care_plan_id),
    )
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    row = await db_session.get(JobRecord, record_id)
    assert row is not None
    assert row.status == JobStatus.FAILED
    assert row.error_code == "REQUIRED_INFO_MISSING"
    # Nothing was generated.
    revisions = list(
        await db_session.scalars(
            select(PlanRevision).where(PlanRevision.care_plan_id == care_plan_id)
        )
    )
    assert revisions == []


# --- Revision -------------------------------------------------------------------


async def test_plan_revision_round_trip_with_diff(
    db_session: AsyncSession,
    queue_app: Any,
    worker_session_factory: Any,
    clinics: Any,
    clinician_a: Any,
) -> None:
    clinic_id = clinics[0].id
    for name in ("Published A", "Published B", "Published C", "Published D"):
        await _exercise(db_session, name=name)

    patient, assessment = await _complete_verified_assessment(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        transcript_text="Knee pain descending stairs.",
    )
    care_plan = CarePlan(
        patient_id=patient.id,
        clinician_id=clinician_a.id,
        status=CarePlanStatus.CHANGES_REQUESTED,
    )
    db_session.add(care_plan)
    await db_session.flush()
    care_plan_id = care_plan.id
    draft_record = JobRecord(
        type=JobType.PLAN_DRAFT,
        mock_mode=True,
        clinic_id=clinic_id,
        assessment_id=assessment.id,
        care_plan_id=care_plan_id,
    )
    db_session.add(draft_record)
    await db_session.commit()
    patient_id, draft_record_id = patient.id, draft_record.id

    await _defer(
        queue_app,
        "plan_draft",
        draft_record_id,
        patient_id=str(patient_id),
        care_plan_id=str(care_plan_id),
    )
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    first_items = list(
        await db_session.scalars(
            select(PlanItem).where(PlanItem.care_plan_id == care_plan_id).order_by(PlanItem.order)
        )
    )
    assert len(first_items) == 3

    revision_record = JobRecord(
        type=JobType.PLAN_REVISION,
        mock_mode=True,
        clinic_id=clinic_id,
        care_plan_id=care_plan_id,
    )
    db_session.add(revision_record)
    await db_session.commit()
    revision_record_id = revision_record.id

    await _defer(
        queue_app,
        "plan_revision",
        revision_record_id,
        care_plan_id=str(care_plan_id),
        clinician_prompt=CLINICIAN_PROMPT,
    )
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    row = await db_session.get(JobRecord, revision_record_id)
    assert row is not None
    assert row.status == JobStatus.SUCCEEDED
    assert row.result is not None and row.result["mock"] is True

    revisions = list(
        await db_session.scalars(
            select(PlanRevision)
            .where(PlanRevision.care_plan_id == care_plan_id)
            .order_by(PlanRevision.revision_number)
        )
    )
    assert [r.revision_number for r in revisions] == [1, 2]
    revised = revisions[1]
    assert revised.author_type.value == "AI"
    assert revised.clinician_prompt == CLINICIAN_PROMPT
    assert revised.diff is not None
    assert revised.diff["counts"]["changed"] >= 1  # dosage reduction applied
    assert revised.diff["counts"]["added"] == 1  # the fourth revision item

    new_items = list(
        await db_session.scalars(
            select(PlanItem).where(PlanItem.care_plan_id == care_plan_id).order_by(PlanItem.order)
        )
    )
    assert len(new_items) == 4


# --- SOAP extraction -------------------------------------------------------------


async def test_soap_extraction_mock_writes_assessment(
    db_session: AsyncSession,
    queue_app: Any,
    worker_session_factory: Any,
    clinics: Any,
    clinician_a: Any,
) -> None:
    from app.ai.fixtures import mock_soap_extraction

    # Extraction only writes IN_PROGRESS assessments — a late job must
    # never clobber clinician-edited or verified SOAP fields.
    _, assessment = await make_verified_assessment_with_audio(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        audio_key="audio/none",
        status=AssessmentStatus.IN_PROGRESS,
    )
    assessment_id = assessment.id
    record = JobRecord(
        type=JobType.SOAP_EXTRACTION,
        mock_mode=True,
        clinic_id=clinics[0].id,
        assessment_id=assessment_id,
    )
    db_session.add(record)
    await db_session.commit()
    record_id = record.id

    await _defer(queue_app, "soap_extraction", record_id, assessment_id=str(assessment_id))
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    row = await db_session.get(JobRecord, record_id)
    assert row is not None
    assert row.status == JobStatus.SUCCEEDED

    refreshed = await db_session.get(Assessment, assessment_id)
    assert refreshed is not None
    expected = mock_soap_extraction()
    assert refreshed.subjective["content"] == expected.subjective.content
    assert refreshed.objective["needsManualInput"] is True
    assert refreshed.restrictions == [
        item.model_dump() for item in expected.restrictions
    ]
    assert refreshed.extraction_meta is not None
    assert refreshed.extraction_meta["mock"] is True


# --- STT -------------------------------------------------------------------------


async def test_stt_mock_transcribes_from_fixture(
    db_session: AsyncSession,
    queue_app: Any,
    worker_session_factory: Any,
    clinics: Any,
    clinician_a: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.ai.fixtures import mock_stt_result

    audio_key = f"audio/{uuid.uuid4()}"
    fake_storage = FakeStorage({audio_key: b"raw-audio"})
    monkeypatch.setattr(jobs_tasks, "get_storage", lambda: fake_storage)

    _, assessment = await make_verified_assessment_with_audio(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        audio_key=audio_key,
    )
    transcript_id = assessment.transcript_id
    assert transcript_id is not None
    record = JobRecord(
        type=JobType.STT,
        mock_mode=True,
        clinic_id=clinics[0].id,
        assessment_id=assessment.id,
    )
    db_session.add(record)
    await db_session.commit()
    record_id = record.id

    await _defer(queue_app, "stt", record_id, transcript_id=str(transcript_id))
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    row = await db_session.get(JobRecord, record_id)
    assert row is not None
    assert row.status == JobStatus.SUCCEEDED
    assert row.result is not None and row.result["textLength"] == len(mock_stt_result().text)

    refreshed = await db_session.get(Transcript, transcript_id)
    assert refreshed is not None
    assert refreshed.text == mock_stt_result().text
    assert refreshed.segments == [s.model_dump() for s in mock_stt_result().segments]


# --- Post-validation edge ---------------------------------------------------------


async def test_draft_rejects_unpublished_only_catalogue(
    db_session: AsyncSession,
    clinics: Any,
    clinician_a: Any,
) -> None:
    """Direct handler call: a catalogue with only DRAFT exercises yields the
    needsManualInput/manual-builder fallback, not an error."""
    from app.ai.generate_plan import run_plan_draft_job

    await _exercise(db_session, name="Draft only", status=ExerciseStatus.DRAFT)
    patient, _assessment = await _complete_verified_assessment(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        transcript_text="Knee pain.",
    )
    care_plan = CarePlan(
        patient_id=patient.id,
        clinician_id=clinician_a.id,
        status=CarePlanStatus.DRAFT,
    )
    db_session.add(care_plan)
    await db_session.flush()

    result = await run_plan_draft_job(
        db_session,
        patient_id=patient.id,
        care_plan_id=care_plan.id,
        generate=None,
    )
    assert result["needsManualInput"] is True
    assert result["reason"] == "no_published_exercises"


# --- Feedback-safe persistence ---------------------------------------------------


async def test_revision_preserves_feedback_history(
    db_session: AsyncSession,
    queue_app: Any,
    worker_session_factory: Any,
    clinics: Any,
    clinician_a: Any,
) -> None:
    """Feedback rows reference plan_items.id with ON DELETE CASCADE — a
    revision must never destroy them (plan §3: history survives)."""
    from datetime import date

    from app.models import Feedback
    from app.models.enums import FeedbackCompletion

    clinic_id = clinics[0].id
    for name in ("Published A", "Published B", "Published C", "Published D"):
        await _exercise(db_session, name=name)

    patient, assessment = await _complete_verified_assessment(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        transcript_text="Knee pain descending stairs.",
    )
    care_plan = CarePlan(
        patient_id=patient.id,
        clinician_id=clinician_a.id,
        status=CarePlanStatus.CHANGES_REQUESTED,
    )
    db_session.add(care_plan)
    await db_session.flush()
    care_plan_id = care_plan.id
    draft_record = JobRecord(
        type=JobType.PLAN_DRAFT,
        mock_mode=True,
        clinic_id=clinics[0].id,
        assessment_id=assessment.id,
        care_plan_id=care_plan_id,
    )
    db_session.add(draft_record)
    await db_session.commit()
    patient_id, draft_record_id = patient.id, draft_record.id

    await _defer(
        queue_app,
        "plan_draft",
        draft_record_id,
        patient_id=str(patient_id),
        care_plan_id=str(care_plan_id),
    )
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    first_items = list(
        await db_session.scalars(
            select(PlanItem)
            .where(PlanItem.care_plan_id == care_plan_id, PlanItem.is_active.is_(True))
            .order_by(PlanItem.order)
        )
    )
    assert len(first_items) == 3
    item_ids = {item.exercise_id: item.id for item in first_items}
    # Patient logs feedback against two items.
    for exercise_id in list(item_ids)[:2]:
        db_session.add(
            Feedback(
                plan_item_id=item_ids[exercise_id],
                patient_id=patient_id,
                date=date(2026, 11, 13),
                completion=FeedbackCompletion.FULL,
                difficulty=3,
            )
        )
    revision_record = JobRecord(
        type=JobType.PLAN_REVISION,
        mock_mode=True,
        clinic_id=clinic_id,
        care_plan_id=care_plan_id,
    )
    db_session.add(revision_record)
    await db_session.commit()
    revision_record_id = revision_record.id

    await _defer(
        queue_app,
        "plan_revision",
        revision_record_id,
        care_plan_id=str(care_plan_id),
        clinician_prompt=CLINICIAN_PROMPT,
    )
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    row = await db_session.get(JobRecord, revision_record_id)
    assert row is not None and row.status == JobStatus.SUCCEEDED

    # Every feedback row survived the revision.
    feedback = list(
        await db_session.scalars(select(Feedback).where(Feedback.patient_id == patient_id))
    )
    assert len(feedback) == 2
    # ...and the PlanItems they reference still exist (updated in place or
    # archived, never deleted).
    for entry in feedback:
        assert await db_session.get(PlanItem, entry.plan_item_id) is not None


async def test_extraction_transitions_in_progress_to_awaiting_verification(
    db_session: AsyncSession,
    queue_app: Any,
    worker_session_factory: Any,
    clinics: Any,
    clinician_a: Any,
) -> None:
    """Plan §3 state machine: extraction reaching a terminal state moves the
    assessment IN_PROGRESS → AWAITING_VERIFICATION (VERIFIED never regressed)."""
    patient = None
    from app.models import Patient
    from app.models.enums import TranscriptSource

    patient = Patient(clinic_id=clinics[0].id, assigned_clinician_id=clinician_a.id)
    db_session.add(patient)
    await db_session.flush()
    transcript = Transcript(source=TranscriptSource.PASTE, text="Pasted notes.")
    db_session.add(transcript)
    await db_session.flush()
    assessment = Assessment(
        patient_id=patient.id,
        clinician_id=clinician_a.id,
        status=AssessmentStatus.IN_PROGRESS,
        transcript_id=transcript.id,
    )
    db_session.add(assessment)
    await db_session.flush()
    assessment_id = assessment.id
    record = JobRecord(
        type=JobType.SOAP_EXTRACTION,
        mock_mode=True,
        clinic_id=clinics[0].id,
        assessment_id=assessment_id,
    )
    db_session.add(record)
    await db_session.commit()
    record_id = record.id

    await _defer(queue_app, "soap_extraction", record_id, assessment_id=str(assessment_id))
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    refreshed = await db_session.get(Assessment, assessment_id)
    assert refreshed is not None
    assert refreshed.status == AssessmentStatus.AWAITING_VERIFICATION
    assert refreshed.extraction_meta is not None
    # Taxonomy suggestions persisted for the SOAP editor preselection.
    assert refreshed.extraction_meta["pathwayName"] == "Patellofemoral pain"


# --- Stale-job guards (reflection round 1) ---------------------------------------


async def test_stale_revision_job_never_writes_approved_plan(
    db_session: AsyncSession,
    queue_app: Any,
    worker_session_factory: Any,
    clinics: Any,
    clinician_a: Any,
) -> None:
    """LLM output must never overwrite clinical state (plan §2 rule 1): a
    revision job that lands after the clinician approved is a no-op."""
    clinic_id = clinics[0].id
    for name in ("Published A", "Published B", "Published C", "Published D"):
        await _exercise(db_session, name=name)

    patient, assessment = await _complete_verified_assessment(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        transcript_text="Knee pain descending stairs.",
    )
    care_plan = CarePlan(
        patient_id=patient.id,
        clinician_id=clinician_a.id,
        status=CarePlanStatus.PENDING_REVIEW,
    )
    db_session.add(care_plan)
    await db_session.flush()
    care_plan_id = care_plan.id
    draft_record = JobRecord(
        type=JobType.PLAN_DRAFT,
        mock_mode=True,
        clinic_id=clinic_id,
        assessment_id=assessment.id,
        care_plan_id=care_plan_id,
    )
    db_session.add(draft_record)
    await db_session.commit()
    patient_id, draft_record_id = patient.id, draft_record.id

    # The draft lands normally (revision #1).
    await _defer(
        queue_app,
        "plan_draft",
        draft_record_id,
        patient_id=str(patient_id),
        care_plan_id=str(care_plan_id),
    )
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    care_plan = await db_session.get(CarePlan, care_plan_id)
    assert care_plan is not None
    items_before = list(
        await db_session.scalars(
            select(PlanItem).where(
                PlanItem.care_plan_id == care_plan_id, PlanItem.is_active.is_(True)
            )
        )
    )
    version_before = care_plan.version
    assert len(items_before) == 3

    # The clinician approves while a revision job is in flight…
    care_plan.status = CarePlanStatus.APPROVED
    await db_session.commit()

    revision_record = JobRecord(
        type=JobType.PLAN_REVISION,
        mock_mode=True,
        clinic_id=clinic_id,
        care_plan_id=care_plan_id,
    )
    db_session.add(revision_record)
    await db_session.commit()
    revision_record_id = revision_record.id

    await _defer(
        queue_app,
        "plan_revision",
        revision_record_id,
        care_plan_id=str(care_plan_id),
        clinician_prompt=CLINICIAN_PROMPT,
    )
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    row = await db_session.get(JobRecord, revision_record_id)
    assert row is not None
    assert row.status == JobStatus.SUCCEEDED
    assert row.result == {"skipped": "plan_not_editable"}

    # Nothing was written: same items, same version, still APPROVED, and no
    # revision #2.
    refreshed = await db_session.get(CarePlan, care_plan_id)
    assert refreshed is not None
    assert refreshed.status is CarePlanStatus.APPROVED
    assert refreshed.version == version_before
    items_after = list(
        await db_session.scalars(
            select(PlanItem).where(
                PlanItem.care_plan_id == care_plan_id, PlanItem.is_active.is_(True)
            )
        )
    )
    assert {item.id for item in items_after} == {item.id for item in items_before}
    revisions = list(
        await db_session.scalars(
            select(PlanRevision).where(PlanRevision.care_plan_id == care_plan_id)
        )
    )
    assert len(revisions) == 1


async def test_ai_jobs_bump_optimistic_lock_version(
    db_session: AsyncSession,
    queue_app: Any,
    worker_session_factory: Any,
    clinics: Any,
    clinician_a: Any,
) -> None:
    """A clinician holding a stale snapshot must hit the 409 reload prompt
    after an AI draft lands, never silently overwrite it."""
    for name in ("Published A", "Published B", "Published C", "Published D"):
        await _exercise(db_session, name=name)

    patient, assessment = await _complete_verified_assessment(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        transcript_text="Knee pain descending stairs.",
    )
    care_plan = CarePlan(
        patient_id=patient.id,
        clinician_id=clinician_a.id,
        status=CarePlanStatus.DRAFT,
    )
    db_session.add(care_plan)
    await db_session.flush()
    care_plan_id = care_plan.id
    record = JobRecord(
        type=JobType.PLAN_DRAFT,
        mock_mode=True,
        clinic_id=clinics[0].id,
        assessment_id=assessment.id,
        care_plan_id=care_plan_id,
    )
    db_session.add(record)
    await db_session.commit()
    patient_id, record_id = patient.id, record.id

    await _defer(
        queue_app,
        "plan_draft",
        record_id,
        patient_id=str(patient_id),
        care_plan_id=str(care_plan_id),
    )
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    refreshed = await db_session.get(CarePlan, care_plan_id)
    assert refreshed is not None
    assert refreshed.version == 2
    assert refreshed.status is CarePlanStatus.PENDING_REVIEW


async def test_prompt_stt_deletes_audio_after_success(
    db_session: AsyncSession,
    queue_app: Any,
    worker_session_factory: Any,
    clinics: Any,
    clinician_a: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Dictation audio (purpose=prompt) has no assessment lifecycle to purge
    it — the STT job deletes the raw object once the text is delivered."""
    from tests.db.helpers import FakeStorage

    audio_key = f"audio/{uuid.uuid4()}"
    fake_storage = FakeStorage({audio_key: b"prompt-audio"})
    monkeypatch.setattr(jobs_tasks, "get_storage", lambda: fake_storage)

    transcript = Transcript(
        source=TranscriptSource.RECORDING,
        audio_object_key=audio_key,
        audio_content_type="audio/webm",
    )
    db_session.add(transcript)
    await db_session.flush()
    record = JobRecord(
        type=JobType.STT,
        mock_mode=True,
        clinic_id=clinics[0].id,
    )
    db_session.add(record)
    await db_session.commit()
    transcript_id = transcript.id

    await _defer(
        queue_app,
        "stt",
        record.id,
        transcript_id=str(transcript_id),
        include_text=True,
    )
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    refreshed = await db_session.get(Transcript, transcript_id)
    assert refreshed is not None
    assert refreshed.audio_object_key is None
    assert refreshed.text is not None and len(refreshed.text) > 0
    assert audio_key not in fake_storage.objects


async def test_stale_extraction_job_never_writes_non_in_progress_assessment(
    db_session: AsyncSession,
    queue_app: Any,
    worker_session_factory: Any,
    clinics: Any,
    clinician_a: Any,
) -> None:
    """A late extraction must never clobber clinician-edited SOAP fields on
    an assessment that already left IN_PROGRESS (plan §2 rule 1)."""
    _, assessment = await make_verified_assessment_with_audio(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        audio_key="audio/none",
        status=AssessmentStatus.AWAITING_VERIFICATION,
        transcript_text="Clinician-edited notes.",
    )
    assessment.subjective = {"content": "Manual notes.", "source": "manual"}
    assessment_id = assessment.id
    record = JobRecord(
        type=JobType.SOAP_EXTRACTION,
        mock_mode=True,
        clinic_id=clinics[0].id,
        assessment_id=assessment_id,
    )
    db_session.add(record)
    await db_session.commit()
    record_id = record.id

    await _defer(queue_app, "soap_extraction", record_id, assessment_id=str(assessment_id))
    async with queue_app.open_async() as opened:
        await drain_queue(opened, db_session)

    await db_session.rollback()
    db_session.expire_all()
    row = await db_session.get(JobRecord, record_id)
    assert row is not None
    assert row.status == JobStatus.SUCCEEDED
    assert row.result == {"skipped": "assessment_not_in_progress"}

    refreshed = await db_session.get(Assessment, assessment_id)
    assert refreshed is not None
    assert refreshed.status is AssessmentStatus.AWAITING_VERIFICATION
    assert refreshed.subjective == {"content": "Manual notes.", "source": "manual"}


# --- Mid-call approval race (task 8 verification) --------------------------------


async def test_revision_job_never_writes_plan_approved_during_llm_call(
    db_session: AsyncSession,
    worker_session_factory: Any,
    clinics: Any,
    clinician_a: Any,
) -> None:
    """The window the start-of-job guard cannot see: the clinician approves
    while the gateway call is still in flight. The job re-checks the plan
    under a row lock before writing, so the late LLM output is dropped and
    never reaches the now patient-visible plan (plan §2 rule 1)."""
    from app.ai.generate_plan import run_plan_draft_job
    from app.ai.revise_plan import run_plan_revision_job

    for name in ("Published A", "Published B", "Published C", "Published D"):
        await _exercise(db_session, name=name)
    patient, _assessment = await _complete_verified_assessment(
        db_session,
        clinic=clinics[0],
        clinician=clinician_a,
        transcript_text="Knee pain descending stairs.",
    )
    care_plan = CarePlan(
        patient_id=patient.id,
        clinician_id=clinician_a.id,
        status=CarePlanStatus.DRAFT,
    )
    db_session.add(care_plan)
    await db_session.flush()
    # Revision #1 (mock draft), then the clinician requests changes.
    await run_plan_draft_job(
        db_session, patient_id=patient.id, care_plan_id=care_plan.id, generate=None
    )
    care_plan.status = CarePlanStatus.CHANGES_REQUESTED
    await db_session.commit()
    care_plan_id = care_plan.id
    items_before = {
        row.id
        for row in await db_session.scalars(
            select(PlanItem).where(
                PlanItem.care_plan_id == care_plan_id, PlanItem.is_active.is_(True)
            )
        )
    }
    assert items_before
    revised_exercise_id = await _exercise_id_by_name(db_session, "Published D")

    async def approve_while_thinking(payload: dict[str, object]) -> dict[str, Any]:
        # A different session (the clinician's request) approves and commits
        # while the job is still waiting on the gateway.
        async with worker_session_factory() as clinician_session:
            plan = await clinician_session.get(CarePlan, care_plan_id)
            assert plan is not None
            plan.status = CarePlanStatus.APPROVED
            plan.version += 1
            await clinician_session.commit()
        return {
            "items": [
                {
                    "exercise_id": str(revised_exercise_id),
                    "dosage": {"sets": 2, "reps": 8, "rest_seconds": 60},
                    "schedule_days": [0, 2, 4],
                    "rationale": "Revised after the clinician already approved.",
                    "protocol_references": [],
                }
            ]
        }

    async with worker_session_factory() as job_session:
        result = await run_plan_revision_job(
            job_session,
            care_plan_id=care_plan_id,
            clinician_prompt=CLINICIAN_PROMPT,
            revise=approve_while_thinking,
        )
        await job_session.commit()

    assert result == {"skipped": "plan_not_editable"}
    db_session.expire_all()
    refreshed = await db_session.get(CarePlan, care_plan_id)
    assert refreshed is not None
    assert refreshed.status is CarePlanStatus.APPROVED
    items_after = {
        row.id
        for row in await db_session.scalars(
            select(PlanItem).where(
                PlanItem.care_plan_id == care_plan_id, PlanItem.is_active.is_(True)
            )
        )
    }
    assert items_after == items_before
    revisions = list(
        await db_session.scalars(
            select(PlanRevision).where(PlanRevision.care_plan_id == care_plan_id)
        )
    )
    assert len(revisions) == 1
