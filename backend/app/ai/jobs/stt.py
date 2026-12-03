"""STT job (plan §4 item 1): audio → transcript text + segments.

Mock mode resolves from the typed fixture after the deliberate delay; real
mode downloads the audio from storage and calls the gateway audio endpoint.
The handler takes injected ports (session + storage + a transcribe callable
or None for mock) so it is unit-testable with fakes (plan §10).
"""

import time
import uuid
from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.config import mock_job_delay
from app.ai.fixtures import mock_stt_result
from app.ai.schemas import SttResult
from app.models import Transcript
from app.storage.base import Storage

Transcribe = Callable[[bytes, str, str], Awaitable[SttResult]]


async def run_stt_job(
    session: AsyncSession,
    storage: Storage,
    *,
    transcript_id: uuid.UUID,
    transcribe: Transcribe | None,
    include_text: bool = False,
) -> dict[str, object]:
    """Transcribe one transcript's audio. `transcribe=None` selects mock mode.

    Returns the JobRecord result payload: IDs and metadata only — the
    transcript text itself lives on the Transcript row, never in logs.
    The one exception is `include_text=True` (the Request-changes mic
    button, plan §6.2): the prompt transcript has no assessment to carry
    its text, so the polled job result is the delivery channel — visible
    to the owning clinician only, like the transcript itself.
    """
    transcript = await session.get(Transcript, transcript_id)
    if transcript is None:
        return {"skipped": "transcript_not_found"}
    key = transcript.audio_object_key
    if not key:
        return {"skipped": "no_audio"}

    started = time.monotonic()
    if transcribe is None:
        await mock_job_delay()
        result = mock_stt_result()
    else:
        audio = await storage.get_object(key)
        # Gateways infer the container format from the filename extension —
        # use the upload's validated content type (webm fallback for legacy
        # rows recorded before the column existed).
        content_type = transcript.audio_content_type or "audio/webm"
        extension = content_type.split("/", 1)[-1].split(";")[0].strip() or "webm"
        result = await transcribe(audio, f"audio.{extension}", content_type)

    transcript.text = result.text
    transcript.segments = [segment.model_dump() for segment in result.segments]
    if result.duration_seconds is not None:
        transcript.duration_seconds = result.duration_seconds

    if include_text:
        # Prompt-purpose dictation (the Request-changes mic button): the
        # transcribed text is delivered via the job result, so the raw audio
        # — the most sensitive asset (plan §7) — is deleted immediately.
        # There is no assessment lifecycle to purge it later.
        await storage.delete_object(key)
        transcript.audio_object_key = None

    await session.flush()

    result_payload: dict[str, object] = {
        "transcriptId": str(transcript_id),
        "textLength": len(result.text),
        "segmentCount": len(result.segments),
        "latencyMs": int((time.monotonic() - started) * 1000),
    }
    if include_text:
        result_payload["text"] = result.text
    return result_payload
