"""SQLAlchemy models for every §3 entity. Import all modules so Alembic
(and anything else using Base.metadata) sees the complete schema."""

from app.models.assessment import Assessment, Transcript
from app.models.audit import AuditLog
from app.models.clinic import Clinic, ClinicMember
from app.models.exercise import Exercise
from app.models.feedback import Feedback
from app.models.job import JobRecord
from app.models.patient import Patient, PatientInvitation
from app.models.plan import CarePlan, PlanApproval, PlanItem, PlanRevision
from app.models.rate_limit import RateLimitAttempt
from app.models.taxonomy import Pathway, Stage
from app.models.user import ConsentRecord, Session, User

__all__ = [
    "Assessment",
    "AuditLog",
    "CarePlan",
    "Clinic",
    "ClinicMember",
    "ConsentRecord",
    "Exercise",
    "Feedback",
    "JobRecord",
    "Pathway",
    "Patient",
    "PatientInvitation",
    "PlanApproval",
    "PlanItem",
    "PlanRevision",
    "RateLimitAttempt",
    "Session",
    "Stage",
    "Transcript",
    "User",
]
