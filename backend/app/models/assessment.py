import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import TimestampMixin, UuidPrimaryKeyMixin
from app.models.enums import AssessmentStatus, TranscriptSource


class Transcript(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "transcripts"

    source: Mapped[TranscriptSource] = mapped_column(
        Enum(TranscriptSource, native_enum=False), nullable=False
    )
    # Nulled once the audio object is purged; always null for PASTE.
    audio_object_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    # The upload's validated audio/* MIME type — the STT job needs it to name
    # the file for the gateway (it infers the container from the extension).
    audio_content_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(nullable=True)
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # [{start, end, text, speaker?}]
    segments: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, default=list, nullable=False
    )


class Assessment(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "assessments"

    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    clinician_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status: Mapped[AssessmentStatus] = mapped_column(
        Enum(AssessmentStatus, native_enum=False),
        nullable=False,
        default=AssessmentStatus.IN_PROGRESS,
    )
    transcript_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("transcripts.id", ondelete="SET NULL"), nullable=True
    )
    # SOAP fields as JSONB: {content, source: ai|manual, confidence, needsManualInput}.
    subjective: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    objective: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    assessment: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    plan: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    # Structured restriction list.
    restrictions: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    # Taxonomy refs + snapshot so taxonomy edits never mutate history.
    pathway_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("pathways.id", ondelete="SET NULL"), nullable=True
    )
    stage_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("stages.id", ondelete="SET NULL"), nullable=True
    )
    pathway_snapshot: Mapped[dict[str, object] | None] = mapped_column(
        JSONB, nullable=True
    )
    stage_snapshot: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    # {model, latency_ms, token_usage} — no PHI, metadata only.
    extraction_meta: Mapped[dict[str, object] | None] = mapped_column(
        JSONB, nullable=True
    )
    # Gaps that drive the clarification UI.
    missing_fields: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
