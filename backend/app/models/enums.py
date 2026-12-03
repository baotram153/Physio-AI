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


class SymptomResponse(enum.StrEnum):
    """How the patient's symptoms responded to the session (plan §6.2
    feedback sheet). Stored as text in `feedback.symptom_response`."""

    NONE = "NONE"
    BETTER = "BETTER"
    SAME = "SAME"
    WORSE = "WORSE"


class SymptomOnset(enum.StrEnum):
    DURING = "DURING"
    AFTER = "AFTER"
    NEXT_DAY = "NEXT_DAY"


class SymptomDuration(enum.StrEnum):
    MINUTES = "MINUTES"
    HOURS = "HOURS"
    OVER_A_DAY = "OVER_A_DAY"


class FeedbackBarrierType(enum.StrEnum):
    MISSING_EQUIPMENT = "MISSING_EQUIPMENT"
    UNCLEAR_INSTRUCTIONS = "UNCLEAR_INSTRUCTIONS"
    PAIN = "PAIN"
    TIME = "TIME"
    OTHER = "OTHER"


class IllustrationKey(enum.StrEnum):
    """Movement patterns of the parameterized SVG rig (plan §3). The frontend
    rig derives its pattern map from the generated type of this enum."""

    PUSH = "push"
    PULL = "pull"
    HINGE = "hinge"
    HOLD_ISOMETRIC = "hold_isometric"
    ROTATE = "rotate"
    BRACE = "brace"


ILLUSTRATION_KEYS = frozenset(key.value for key in IllustrationKey)


def enum_or_none[E: enum.StrEnum](enum_type: type[E], value: str | None) -> E | None:
    """A value stored in a plain text column (e.g. feedback symptom choices)
    back as its enum; unknown values read as None instead of failing the
    response."""
    if value is None:
        return None
    try:
        return enum_type(value)
    except ValueError:
        return None
