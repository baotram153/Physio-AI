"""Audio purge job (plan §4 item 5).

Triggered when an assessment transitions to VERIFIED: deletes the raw audio
object from storage (the most sensitive asset), nulls the Transcript audio
key, and appends a `PURGE_AUDIO` audit row. Transcript + SOAP are retained.
Skipped entirely when `AUDIO_AUTO_DELETE=false` (dev escape).

The handler takes explicit injected ports — an AsyncSession and a `Storage` —
so it is unit-testable with fakes (plan §10).
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.models import Assessment, Transcript
from app.models.enums import AssessmentStatus
from app.storage.base import Storage


async def purge_assessment_audio(
    session: AsyncSession,
    storage: Storage,
    *,
    assessment_id: uuid.UUID,
    audio_auto_delete: bool,
    audit_salt: str,
) -> dict[str, object]:
    """Purge the audio for one verified assessment; returns the JobRecord
    result payload (machine-readable skips, never PHI)."""
    if not audio_auto_delete:
        return {"skipped": "audio_auto_delete_disabled"}

    assessment = await session.get(Assessment, assessment_id)
    if assessment is None or assessment.status is not AssessmentStatus.VERIFIED:
        # Defense in depth: the purge is only ever triggered by verification,
        # but a mis-enqueued job must not delete pre-verification audio.
        return {"skipped": "not_verified"}
    if assessment.transcript_id is None:
        return {"skipped": "no_audio"}

    transcript = await session.get(Transcript, assessment.transcript_id)
    if transcript is None or transcript.audio_object_key is None:
        return {"skipped": "no_audio"}

    object_key = transcript.audio_object_key
    await storage.delete_object(object_key)
    transcript.audio_object_key = None
    await record_audit(
        session,
        action="PURGE_AUDIO",
        target_type="assessment",
        target_id=assessment_id,
        # No PHI — lengths/IDs only.
        payload={"audioObjectKeyLength": len(object_key)},
        salt=audit_salt,
    )
    return {"purged": True}
