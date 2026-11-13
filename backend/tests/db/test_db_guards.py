"""DB-level guarantees (plan §3 / §10): the partial unique index enforcing at
most one APPROVED care plan per patient, the append-only audit guards, and the
feedback one-row-per-(planItem, date) uniqueness."""

import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AuditLog,
    CarePlan,
    Clinic,
    Feedback,
    Patient,
    PlanItem,
    User,
)
from app.models.enums import (
    CarePlanStatus,
    FeedbackCompletion,
    OnboardingStatus,
    UserRole,
)

pytestmark = pytest.mark.db


async def _make_fixture_set(session: AsyncSession) -> tuple[Patient, User]:
    """Clinic + clinician + patient (the minimum graph the plan tables need)."""
    clinic = Clinic(name=f"clinic-{uuid.uuid4().hex[:8]}", timezone="UTC")
    session.add(clinic)
    await session.flush()

    clinician = User(
        email=f"clin-{uuid.uuid4().hex[:8]}@test.local",
        password_hash="x",
        role=UserRole.CLINICIAN,
        name="Test Clinician",
    )
    session.add(clinician)
    await session.flush()

    patient = Patient(
        clinic_id=clinic.id,
        assigned_clinician_id=clinician.id,
        onboarding_status=OnboardingStatus.COMPLETED,
        timezone="America/New_York",
    )
    session.add(patient)
    await session.flush()
    return patient, clinician


async def test_partial_unique_index_blocks_second_approved_plan(
    db_session: AsyncSession,
) -> None:
    patient, clinician = await _make_fixture_set(db_session)

    db_session.add(
        CarePlan(
            patient_id=patient.id,
            clinician_id=clinician.id,
            status=CarePlanStatus.APPROVED,
        )
    )
    await db_session.flush()

    db_session.add(
        CarePlan(
            patient_id=patient.id,
            clinician_id=clinician.id,
            status=CarePlanStatus.APPROVED,
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()


async def test_non_approved_plans_coexist_with_approved(
    db_session: AsyncSession,
) -> None:
    patient, clinician = await _make_fixture_set(db_session)

    for status in (CarePlanStatus.DRAFT, CarePlanStatus.PAUSED, CarePlanStatus.APPROVED):
        db_session.add(
            CarePlan(patient_id=patient.id, clinician_id=clinician.id, status=status)
        )
    await db_session.flush()
    # No IntegrityError: only one APPROVED row exists alongside the others.


async def test_audit_log_append_only(db_session: AsyncSession) -> None:
    row = AuditLog(action="TEST_EVENT", payload={"n": 1})
    db_session.add(row)
    await db_session.flush()

    # UPDATE is rejected — the trigger guard fires for every role.
    with pytest.raises(Exception, match="append-only"):
        await db_session.execute(
            text("UPDATE audit_log SET action = 'TAMPERED' WHERE id = :id"),
            {"id": row.id},
        )
    await db_session.rollback()

    # DELETE is rejected too.
    db_session.add(row)
    await db_session.flush()
    with pytest.raises(Exception, match="append-only"):
        await db_session.execute(
            text("DELETE FROM audit_log WHERE id = :id"), {"id": row.id}
        )
    await db_session.rollback()

    # The REVOKE guard: PUBLIC holds no UPDATE/DELETE privileges.
    has_update = await db_session.execute(
        text("SELECT has_table_privilege('public', 'audit_log', 'UPDATE')")
    )
    has_delete = await db_session.execute(
        text("SELECT has_table_privilege('public', 'audit_log', 'DELETE')")
    )
    assert has_update.scalar() is False
    assert has_delete.scalar() is False

    # The trigger exists on the table.
    trigger = await db_session.execute(
        text(
            "SELECT count(*) FROM pg_trigger "
            "WHERE tgname = 'audit_log_append_only_guard'"
        )
    )
    assert trigger.scalar() == 1


async def _make_plan_item(session: AsyncSession) -> tuple[PlanItem, Patient]:
    patient, clinician = await _make_fixture_set(session)
    exercise = await session.execute(
        text(
            "INSERT INTO exercises (id, name, category, body_regions, instructions, "
            "illustration_key, equipment, precautions, min_sets, max_sets, "
            "min_reps, max_reps, min_rest_seconds, max_rest_seconds, "
            "progression_rules, evidence_references, status, version) "
            "VALUES (:id, 'test ex', 'Knee', '[]', '[]', 'push', '[]', '[]', "
            "1, 3, 8, 15, 30, 60, '{}', '[]', 'DRAFT', 1) RETURNING id"
        ),
        {"id": uuid.uuid4()},
    )
    exercise_id = exercise.scalar()
    plan = CarePlan(
        patient_id=patient.id,
        clinician_id=clinician.id,
        status=CarePlanStatus.APPROVED,
    )
    session.add(plan)
    await session.flush()
    item = PlanItem(
        care_plan_id=plan.id,
        exercise_id=exercise_id,
        exercise_version=1,
        dosage={"sets": 3, "reps": 10, "restSeconds": 45},
        schedule_days=[0, 2, 4],
    )
    session.add(item)
    await session.flush()
    return item, patient


async def test_feedback_unique_per_plan_item_and_date(
    db_session: AsyncSession,
) -> None:
    item, patient = await _make_plan_item(db_session)

    today = date.today()
    db_session.add(
        Feedback(
            plan_item_id=item.id,
            patient_id=patient.id,
            date=today,
            completion=FeedbackCompletion.FULL,
            difficulty=3,
        )
    )
    await db_session.flush()

    # Same (plan_item, date) again -> rejected. The failed flush invalidates
    # the transaction, so the fixture rows roll back with it.
    db_session.add(
        Feedback(
            plan_item_id=item.id,
            patient_id=patient.id,
            date=today,
            completion=FeedbackCompletion.PARTIAL,
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()

    # Rebuild the fixtures, then: different dates for the same item are fine.
    item, patient = await _make_plan_item(db_session)
    db_session.add_all(
        [
            Feedback(
                plan_item_id=item.id,
                patient_id=patient.id,
                date=date.today(),
                completion=FeedbackCompletion.FULL,
            ),
            Feedback(
                plan_item_id=item.id,
                patient_id=patient.id,
                date=date.today() + timedelta(days=1),
                completion=FeedbackCompletion.SKIPPED,
            ),
        ]
    )
    await db_session.flush()


async def test_partial_unique_index_shape(db_session: AsyncSession) -> None:
    indexes = await db_session.execute(
        text(
            "SELECT indexdef FROM pg_indexes "
            "WHERE indexname = 'uq_care_plans_one_approved_per_patient'"
        )
    )
    indexdef = indexes.scalar()
    assert indexdef is not None
    assert "UNIQUE INDEX" in indexdef
    assert "WHERE ((status)::text = 'APPROVED'::text)" in indexdef
