"""Model registry unit tests (no database needed)."""

from app.db.base import Base
from app.models import (
    Assessment,
    CarePlan,
    Patient,
)
from app.models.enums import (
    AssessmentStatus,
    AuthorType,
    CarePlanStatus,
    ExerciseStatus,
    FeedbackBarrierType,
    FeedbackCompletion,
    JobStatus,
    JobType,
    OnboardingStatus,
    TaxonomyStatus,
    TranscriptSource,
    UserRole,
)

EXPECTED_TABLES = {
    "assessments",
    "audit_log",
    "care_plans",
    "clinic_members",
    "clinics",
    "consent_records",
    "exercises",
    "feedback",
    "job_records",
    "pathways",
    "patient_invitations",
    "patients",
    "plan_approvals",
    "plan_items",
    "plan_revisions",
    "rate_limit_attempts",
    "sessions",
    "stages",
    "transcripts",
    "users",
}


def test_all_section3_entities_are_registered() -> None:
    assert set(Base.metadata.tables) == EXPECTED_TABLES


def test_optimistic_lock_version_column_exists() -> None:
    assert CarePlan.__table__.c["version"].name == "version"


def test_patient_timezone_column_exists() -> None:
    assert Patient.__table__.c["timezone"].name == "timezone"


def test_assessment_carries_taxonomy_snapshots() -> None:
    columns = Assessment.__table__.c
    assert "pathway_snapshot" in columns
    assert "stage_snapshot" in columns


def test_partial_unique_index_declared_on_care_plans() -> None:
    indexes = [idx for idx in CarePlan.__table__.indexes if idx.name.startswith("uq_")]
    assert any(
        idx.name == "uq_care_plans_one_approved_per_patient" and idx.unique for idx in indexes
    )


def test_enum_members_match_api_contract() -> None:
    assert {r.value for r in UserRole} == {"ADMIN", "CLINICIAN", "CONTENT_REVIEWER", "PATIENT"}
    assert {s.value for s in CarePlanStatus} == {
        "DRAFT",
        "PENDING_REVIEW",
        "CHANGES_REQUESTED",
        "APPROVED",
        "PAUSED",
        "ARCHIVED",
    }
    assert {s.value for s in AssessmentStatus} == {
        "IN_PROGRESS",
        "AWAITING_VERIFICATION",
        "VERIFIED",
    }
    assert {s.value for s in ExerciseStatus} == {"DRAFT", "PUBLISHED", "ARCHIVED"}
    assert {s.value for s in JobType} == {
        "STT",
        "SOAP_EXTRACTION",
        "PLAN_DRAFT",
        "PLAN_REVISION",
        "AUDIO_PURGE",
    }
    assert {s.value for s in JobStatus} == {"QUEUED", "PROCESSING", "SUCCEEDED", "FAILED"}
    assert {s.value for s in TranscriptSource} == {"RECORDING", "UPLOAD", "PASTE"}
    assert {s.value for s in OnboardingStatus} == {"PENDING", "IN_PROGRESS", "COMPLETED"}
    assert {s.value for s in AuthorType} == {"AI", "CLINICIAN"}
    assert {s.value for s in FeedbackCompletion} == {"FULL", "PARTIAL", "SKIPPED"}
    assert {s.value for s in FeedbackBarrierType} == {
        "MISSING_EQUIPMENT",
        "UNCLEAR_INSTRUCTIONS",
        "PAIN",
        "TIME",
        "OTHER",
    }
    assert {s.value for s in TaxonomyStatus} == {"DRAFT", "PUBLISHED", "ARCHIVED"}
