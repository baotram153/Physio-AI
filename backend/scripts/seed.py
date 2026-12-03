"""Seed the demo dataset (plan §9 task 3).

Creates: 1 demo clinic, demo users for all 4 roles, the Appendix A pathway
taxonomy, the 24 mock exercises of Appendix B (PUBLISHED, reviewer-stamped),
and a demo patient with a VERIFIED assessment + APPROVED care plan and a
two-week feedback history (patient app History tab).

DEMO CREDENTIALS (all users share the same password):
  role              email                       password
  ---------------   -------------------------   -----------
  ADMIN             admin@demo.physio.ai         Demo1234!
  CLINICIAN         clinician@demo.physio.ai     Demo1234!
  CONTENT_REVIEWER  reviewer@demo.physio.ai      Demo1234!
  PATIENT           patient@demo.physio.ai       Demo1234!

Idempotent: re-running without --force is a no-op. `--force` wipes ALL data
in the target database (dev only) and reseeds.

All clinical content is MOCK data — see scripts/seed_data.py.
"""

import argparse
import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

from argon2 import PasswordHasher
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.models import (
    Assessment,
    AuditLog,
    CarePlan,
    Clinic,
    ClinicMember,
    ConsentRecord,
    Exercise,
    Feedback,
    Pathway,
    Patient,
    PlanApproval,
    PlanItem,
    PlanRevision,
    Stage,
    Transcript,
    User,
)
from app.models.enums import (
    AssessmentStatus,
    AuthorType,
    CarePlanStatus,
    ClinicMemberRole,
    ExerciseStatus,
    OnboardingStatus,
    TaxonomyStatus,
    UserRole,
)
from app.schemas.patient_app import FeedbackLogRequest
from app.services import patient_day
from scripts import seed_data

AUDIT_TRIGGER = "audit_log_append_only_guard"


def _now() -> datetime:
    return datetime.now(UTC)


async def _wipe(session: AsyncSession) -> None:
    """Delete all rows, FK-safe order. Dev only."""
    # Audit log is append-only at the DB level; disabling the guard here is the
    # documented DBA escape hatch for full dev resets.
    await session.execute(text(f"ALTER TABLE audit_log DISABLE TRIGGER {AUDIT_TRIGGER}"))
    for model in (
        AuditLog,
        Feedback,
        PlanApproval,
        PlanRevision,
        PlanItem,
        CarePlan,
        Assessment,
        Transcript,
        Patient,  # patient_invitations FK
        ClinicMember,
        Clinic,
        Exercise,
        Stage,
        Pathway,
        User,
    ):
        await session.execute(delete(model))
    await session.execute(text(f"ALTER TABLE audit_log ENABLE TRIGGER {AUDIT_TRIGGER}"))


def _exercise_snapshot(exercise: Exercise) -> dict[str, object]:
    return {
        "name": exercise.name,
        "category": exercise.category,
        "bodyRegions": exercise.body_regions,
        "instructions": exercise.instructions,
        "illustrationKey": exercise.illustration_key,
        "equipment": exercise.equipment,
        "precautions": exercise.precautions,
        "version": exercise.version,
    }


async def seed(session: AsyncSession) -> bool:
    existing = await session.scalar(select(Clinic).where(Clinic.name == seed_data.DEMO_CLINIC_NAME))
    if existing is not None:
        return False

    hasher = PasswordHasher()
    password_hash = hasher.hash(seed_data.DEMO_PASSWORD)
    now = _now()
    # The demo plan was approved just before the seeded feedback history
    # starts, so the Plan tab's "approved on" and History agree.
    approved_at = now - timedelta(days=seed_data.DEMO_FEEDBACK_DAYS + 1)

    # --- Clinic + users ----------------------------------------------------
    clinic = Clinic(name=seed_data.DEMO_CLINIC_NAME, timezone=seed_data.DEMO_CLINIC_TIMEZONE)
    session.add(clinic)
    await session.flush()

    users: dict[str, User] = {}
    for user_spec in seed_data.DEMO_USERS:
        user = User(
            email=user_spec["email"],
            password_hash=password_hash,
            role=UserRole(user_spec["role"]),
            name=user_spec["name"],
        )
        session.add(user)
        users[user_spec["role"]] = user
    await session.flush()

    admin = users["ADMIN"]
    clinician = users["CLINICIAN"]
    reviewer = users["CONTENT_REVIEWER"]
    patient_user = users["PATIENT"]

    session.add(ClinicMember(clinic_id=clinic.id, user_id=admin.id, role=ClinicMemberRole.OWNER))
    session.add(
        ClinicMember(clinic_id=clinic.id, user_id=clinician.id, role=ClinicMemberRole.MEMBER)
    )

    # --- Pathway taxonomy (Appendix A) --------------------------------------
    acl_pathway: Pathway | None = None
    acl_stage2: Stage | None = None
    for pathway_spec in seed_data.PATHWAYS:
        pathway = Pathway(
            name=pathway_spec["name"],
            body_region=pathway_spec["body_region"],
            description=pathway_spec["description"],
            status=TaxonomyStatus.PUBLISHED,
        )
        session.add(pathway)
        await session.flush()
        stages = pathway_spec["stages"]
        for order, stage_name, milestone in stages:
            stage = Stage(
                pathway_id=pathway.id,
                order=order,
                name=stage_name,
                milestone_description=milestone,
                status=TaxonomyStatus.PUBLISHED,
            )
            session.add(stage)
            if pathway_spec["name"] == "ACL reconstruction rehab" and order == 2:
                acl_pathway = pathway
                acl_stage2 = stage
        await session.flush()

    # --- Exercise catalogue (Appendix B) --------------------------------------
    exercises: dict[str, Exercise] = {}
    for exercise_spec in seed_data.EXERCISES:
        hold_seconds = exercise_spec["hold_seconds"]
        if hold_seconds is None:
            min_hold = max_hold = None
        else:
            min_hold, max_hold = hold_seconds
        exercise = Exercise(
            name=exercise_spec["name"],
            category=exercise_spec["category"],
            body_regions=exercise_spec["body_regions"],
            instructions=exercise_spec["instructions"],
            illustration_key=exercise_spec["illustration_key"],
            equipment=exercise_spec["equipment"],
            precautions=exercise_spec["precautions"],
            min_sets=exercise_spec["sets"][0],
            max_sets=exercise_spec["sets"][1],
            min_reps=exercise_spec["reps"][0],
            max_reps=exercise_spec["reps"][1],
            min_hold_seconds=min_hold,
            max_hold_seconds=max_hold,
            min_rest_seconds=seed_data.REST_SECONDS_RANGE[0],
            max_rest_seconds=seed_data.REST_SECONDS_RANGE[1],
            progression_rules=exercise_spec["progression"],
            evidence_references=exercise_spec["evidence"],
            status=ExerciseStatus.PUBLISHED,
            version=1,
            reviewed_by=reviewer.id,
            reviewed_at=now,
        )
        session.add(exercise)
        exercises[exercise_spec["name"]] = exercise
    await session.flush()

    # --- Demo patient ---------------------------------------------------------
    patient = Patient(
        clinic_id=clinic.id,
        user_id=patient_user.id,
        assigned_clinician_id=clinician.id,
        profile={"preferred_name": "Maya"},
        history=seed_data.DEMO_PATIENT["history"],
        goals=seed_data.DEMO_PATIENT["goals"],
        practical_limitations=seed_data.DEMO_PATIENT["practical_limitations"],
        previous_exercise_history=seed_data.DEMO_PATIENT["previous_exercise_history"],
        onboarding_status=OnboardingStatus.COMPLETED,
        onboarding_state={
            "savedSteps": ["profile", "history", "goals", "experience"]
        },
        timezone=seed_data.DEMO_CLINIC_TIMEZONE,
        missing_fields=[],
    )
    session.add(patient)
    # The onboarding-status computation requires an accepted consent record —
    # without one, any later onboarding save would downgrade the seeded
    # COMPLETED patient back to the policy step.
    consent_record = ConsentRecord(
        user_id=patient_user.id,
        policy_version=seed_data.DEMO_POLICY_VERSION,
        payload={"seeded": True},
    )
    session.add(consent_record)
    await session.flush()
    # The consent route records ACCEPT_POLICY — mirror it so the demo audit
    # trail matches production conventions (the other seed events do too).
    session.add(
        AuditLog(
            actor_id=patient_user.id,
            actor_role=UserRole.PATIENT.value,
            action="ACCEPT_POLICY",
            target_type="consent_record",
            target_id=str(consent_record.id),
            payload={"seeded": True},
        )
    )
    await session.flush()

    # --- Demo assessment (VERIFIED) -------------------------------------------
    transcript = Transcript(
        source="PASTE",
        audio_object_key=None,
        duration_seconds=0.0,
        text=seed_data.DEMO_ASSESSMENT["transcript_text"],
        segments=[
            {"start": 0.0, "end": 1.0, "text": seed_data.DEMO_ASSESSMENT["transcript_text"]}
        ],
    )
    session.add(transcript)
    await session.flush()
    assert acl_pathway is not None and acl_stage2 is not None
    assessment = Assessment(
        created_at=approved_at - timedelta(days=3),
        patient_id=patient.id,
        clinician_id=clinician.id,
        status=AssessmentStatus.VERIFIED,
        transcript_id=transcript.id,
        subjective=seed_data.DEMO_ASSESSMENT["subjective"],
        objective=seed_data.DEMO_ASSESSMENT["objective"],
        assessment=seed_data.DEMO_ASSESSMENT["assessment"],
        plan=seed_data.DEMO_ASSESSMENT["plan"],
        restrictions=seed_data.DEMO_ASSESSMENT["restrictions"],
        pathway_id=acl_pathway.id,
        stage_id=acl_stage2.id,
        pathway_snapshot={"name": acl_pathway.name, "bodyRegion": acl_pathway.body_region},
        stage_snapshot={"order": acl_stage2.order, "name": acl_stage2.name},
        extraction_meta={"model": "mock", "latency_ms": 1500, "token_usage": {"total": 0}},
        missing_fields=[],
        verified_at=approved_at - timedelta(days=2),
        verified_by=clinician.id,
    )
    session.add(assessment)
    await session.flush()

    # --- Demo approved care plan ----------------------------------------------
    plan = CarePlan(
        created_at=approved_at - timedelta(days=2),
        patient_id=patient.id,
        clinician_id=clinician.id,
        status=CarePlanStatus.APPROVED,
        # The +4 weeks default the approval sheet suggests (plan §6.2).
        review_date=approved_at.date() + timedelta(weeks=4),
        version=2,
    )
    session.add(plan)
    await session.flush()

    items: list[PlanItem] = []
    for position, item_spec in enumerate(seed_data.DEMO_PLAN_ITEMS):
        exercise = exercises[item_spec["exercise"]]
        item = PlanItem(
            care_plan_id=plan.id,
            exercise_id=exercise.id,
            exercise_version=exercise.version,
            exercise_snapshot=_exercise_snapshot(exercise),
            dosage=item_spec["dosage"],
            schedule_days=item_spec["schedule_days"],
            rationale=item_spec["rationale"],
            cautions=item_spec["cautions"],
            progression_note=item_spec["progression_note"],
            order=position,
        )
        session.add(item)
        items.append(item)
    await session.flush()

    # --- Plan revisions + approval --------------------------------------------
    revision_1 = PlanRevision(
        created_at=approved_at - timedelta(days=1),
        care_plan_id=plan.id,
        revision_number=1,
        author_type=AuthorType.AI,
        author_user_id=None,
        clinician_prompt=None,
        snapshot=[
            {
                "exercise": item.exercise_snapshot["name"],
                "dosage": dict(item.dosage),
                "scheduleDays": list(item.schedule_days),
            }
            for item in items
        ],
        diff=None,
    )
    # Simulate the clinician's request-changes iteration: glute bridge 10 -> 12 reps.
    bridge = next(i for i in items if i.exercise_snapshot["name"] == "Glute bridge")
    revised_bridge_dosage = dict(bridge.dosage)
    revised_bridge_dosage["reps"] = 12
    revision_2 = PlanRevision(
        created_at=approved_at - timedelta(hours=2),
        care_plan_id=plan.id,
        revision_number=2,
        author_type=AuthorType.CLINICIAN,
        author_user_id=clinician.id,
        clinician_prompt="Bump the glute bridge volume up slightly, she tolerates it well.",
        snapshot=[
            {
                "exercise": item.exercise_snapshot["name"],
                "dosage": dict(revised_bridge_dosage)
                if item is bridge
                else dict(item.dosage),
                "scheduleDays": list(item.schedule_days),
            }
            for item in items
        ],
        diff={
            "added": [],
            "removed": [],
            "changed": [
                {"exercise": "Glute bridge", "field": "reps", "old": 10, "new": 12}
            ],
        },
    )
    session.add_all([revision_1, revision_2])
    await session.flush()

    session.add(
        PlanApproval(
            care_plan_id=plan.id,
            approved_at=approved_at,
            approved_by=clinician.id,
            snapshot_revision_id=revision_2.id,
        )
    )

    # --- Demo feedback history (patient app History tab) -----------------------
    # Dates are patient-local days computed with the same service the API
    # uses, so the seeded history lines up with the patient's Today view.
    today = patient_day.patient_local_date(now, patient.timezone)
    for days_ago in range(seed_data.DEMO_FEEDBACK_DAYS, 0, -1):
        if days_ago in seed_data.DEMO_FEEDBACK_MISSED_DAYS:
            continue
        day = today - timedelta(days=days_ago)
        for item in items:
            if not patient_day.is_scheduled_on(item.schedule_days, day):
                continue
            name = str(item.exercise_snapshot["name"])
            fields: dict[str, Any] = {
                "completion": "FULL",
                "sets_done": item.dosage["sets"],
                "reps_done": item.dosage["reps"],
                "difficulty": 2 + days_ago % 2,
                "symptom_response": "NONE",
            }
            fields.update(seed_data.DEMO_FEEDBACK_OVERRIDES.get((days_ago, name), {}))
            # The API's own request model normalizes the demo rows exactly
            # like a real log (a skipped day carries no sets/reps/difficulty).
            log = FeedbackLogRequest.model_validate(fields)
            session.add(
                Feedback(
                    plan_item_id=item.id,
                    patient_id=patient.id,
                    date=day,
                    completion=log.completion,
                    sessions_done=log.sessions_done,
                    sets_done=log.sets_done,
                    reps_done=log.reps_done,
                    difficulty=log.difficulty,
                    symptom_response=log.symptom_response,
                    symptom_onset=log.symptom_onset,
                    symptom_duration=log.symptom_duration,
                    barriers=[barrier.model_dump(mode="json") for barrier in log.barriers],
                    note=log.note,
                )
            )
    await session.flush()

    # --- Audit trail for the demo events ---------------------------------------
    session.add_all(
        [
            AuditLog(
                created_at=approved_at - timedelta(days=2),
                actor_id=clinician.id,
                actor_role=UserRole.CLINICIAN.value,
                action="VERIFY_ASSESSMENT",
                target_type="assessment",
                target_id=str(assessment.id),
                payload={"mock": True},
            ),
            AuditLog(
                created_at=approved_at,
                actor_id=clinician.id,
                actor_role=UserRole.CLINICIAN.value,
                action="APPROVE_PLAN",
                target_type="care_plan",
                target_id=str(plan.id),
                payload={"mock": True},
            ),
            AuditLog(
                created_at=approved_at - timedelta(days=2, minutes=-1),
                actor_id=clinician.id,
                actor_role=UserRole.CLINICIAN.value,
                action="PURGE_AUDIO",
                target_type="assessment",
                target_id=str(assessment.id),
                payload={"mock": True},
            ),
        ]
    )
    return True


async def main(force: bool) -> None:
    settings = get_settings()
    engine = create_async_engine(settings.database_url)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        if force:
            await _wipe(session)
            await session.commit()
            print("seed: wiped existing data (--force)")
        seeded = await seed(session)
        if seeded:
            await session.commit()
            print(f"seed: demo dataset created in {settings.database_url.split('@')[-1]}")
            print(f"seed: {len(seed_data.PATHWAYS)} pathways, "
                  f"{len(seed_data.EXERCISES)} exercises, demo patient + approved plan")
            print("seed: credentials -> admin/clinician/reviewer/patient @demo.physio.ai "
                  f"(password: {seed_data.DEMO_PASSWORD}) — see scripts/seed.py header")
        else:
            print("seed: demo clinic already exists — nothing to do (use --force to reseed)")
    await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        action="store_true",
        help="wipe ALL data in the target database before seeding (dev only)",
    )
    args = parser.parse_args()
    asyncio.run(main(force=args.force))
