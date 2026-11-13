import enum


class UserRole(enum.StrEnum):
    ADMIN = "ADMIN"
    CLINICIAN = "CLINICIAN"
    CONTENT_REVIEWER = "CONTENT_REVIEWER"
    PATIENT = "PATIENT"


class ClinicMemberRole(enum.StrEnum):
    OWNER = "OWNER"
    MEMBER = "MEMBER"


class OnboardingStatus(enum.StrEnum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class AssessmentStatus(enum.StrEnum):
    IN_PROGRESS = "IN_PROGRESS"
    AWAITING_VERIFICATION = "AWAITING_VERIFICATION"
    VERIFIED = "VERIFIED"


class TranscriptSource(enum.StrEnum):
    RECORDING = "RECORDING"
    UPLOAD = "UPLOAD"
    PASTE = "PASTE"


class TaxonomyStatus(enum.StrEnum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class ExerciseStatus(enum.StrEnum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class CarePlanStatus(enum.StrEnum):
    DRAFT = "DRAFT"
    PENDING_REVIEW = "PENDING_REVIEW"
    CHANGES_REQUESTED = "CHANGES_REQUESTED"
    APPROVED = "APPROVED"
    PAUSED = "PAUSED"
    ARCHIVED = "ARCHIVED"


class AuthorType(enum.StrEnum):
    AI = "AI"
    CLINICIAN = "CLINICIAN"


class JobType(enum.StrEnum):
    STT = "STT"
    SOAP_EXTRACTION = "SOAP_EXTRACTION"
    PLAN_DRAFT = "PLAN_DRAFT"
    PLAN_REVISION = "PLAN_REVISION"
    AUDIO_PURGE = "AUDIO_PURGE"


class JobStatus(enum.StrEnum):
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class FeedbackCompletion(enum.StrEnum):
    FULL = "FULL"
    PARTIAL = "PARTIAL"
    SKIPPED = "SKIPPED"


class FeedbackBarrierType(enum.StrEnum):
    MISSING_EQUIPMENT = "MISSING_EQUIPMENT"
    UNCLEAR_INSTRUCTIONS = "UNCLEAR_INSTRUCTIONS"
    PAIN = "PAIN"
    TIME = "TIME"
    OTHER = "OTHER"


ILLUSTRATION_KEYS = frozenset(
    {"push", "pull", "hinge", "hold_isometric", "rotate", "brace"}
)
