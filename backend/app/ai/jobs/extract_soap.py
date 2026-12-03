"""SOAP extraction job (plan §4 item 2): transcript → structured SOAP.

Mock mode resolves from the typed fixture after the deliberate delay; real
mode calls the gateway chat endpoint. Output is untrusted input: parsed by
`parse_with_retry` (one retry on schema failure) and, on a second failure,
degraded to the all-fields `needsManualInput` fallback for the clinician
SOAP editor. Per-field confidence below `MIN_CONFIDENCE` marks that field
`needsManualInput`. The job writes the assessment's SOAP JSONB fields,
restrictions, missing_fields, and extraction metadata (taxonomy suggestions,
latency, mock flag — never content).

When the extraction pipeline reaches a terminal state the assessment moves
IN_PROGRESS → AWAITING_VERIFICATION (plan §3 state machine; VERIFIED is
terminal and never regressed here).
"""

import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.config import mock_job_delay
from app.ai.fixtures import mock_soap_extraction
from app.ai.schemas import SoapExtraction
from app.ai.validate import (
    apply_confidence_threshold,
    manual_fallback_extraction,
    parse_with_retry,
)
from app.models import Assessment, Transcript
from app.models.enums import AssessmentStatus

ExtractionCaller = Callable[[dict[str, object]], Awaitable[dict[str, Any]]]


async def run_soap_extraction_job(
    session: AsyncSession,
    *,
    assessment_id: uuid.UUID,
    extract: ExtractionCaller | None,
    patient_context: dict[str, object] | None = None,
) -> dict[str, object]:
    """Extract SOAP for one assessment. `extract=None` selects mock mode."""
    assessment = await session.get(Assessment, assessment_id)
    if assessment is None:
        return {"skipped": "assessment_not_found"}
    if assessment.status is not AssessmentStatus.IN_PROGRESS:
        # The pipeline moved on (or the clinician verified) while this job
        # was queued — stale AI output must never overwrite clinician-edited
        # SOAP fields (plan §2 rule 1). Mirrors the API's extract endpoint,
        # which only accepts IN_PROGRESS assessments.
        return {"skipped": "assessment_not_in_progress"}
    if not assessment.transcript_id:
        return {"skipped": "no_transcript"}

    transcript = await session.get(Transcript, assessment.transcript_id)
    if transcript is None or not (transcript.text or "").strip():
        # Nothing usable → the SOAP editor opens in manual-entry mode with
        # gaps populated (plan §5) — still a graceful, succeeded job.
        _write_extraction(
            assessment,
            manual_fallback_extraction(),
            meta={"mock": extract is None},
        )
        _await_verification(assessment)
        return {"needsManualInput": _soap_field_names()}

    started = time.monotonic()
    if extract is None:
        await mock_job_delay()
        extraction = mock_soap_extraction()
        mock = True
    else:
        payload: dict[str, object] = {"transcript": transcript.text}
        if patient_context:
            payload["patient"] = patient_context
        parsed = await parse_with_retry(lambda: extract(payload), SoapExtraction)
        if parsed is None:
            extraction = manual_fallback_extraction()
            meta: dict[str, object] = {"mock": False, "schemaFailure": True}
            _write_extraction(assessment, extraction, meta=meta)
            _await_verification(assessment)
            return {"needsManualInput": _soap_field_names()}
        extraction = parsed
        mock = False

    # The confidence threshold applies to mock and real output alike —
    # fixtures must satisfy the same contract as the gateway.
    extraction = apply_confidence_threshold(extraction)
    meta = {
        "mock": mock,
        "latencyMs": int((time.monotonic() - started) * 1000),
        "pathwayName": extraction.pathway_name,
        "stageName": extraction.stage_name,
    }
    _write_extraction(assessment, extraction, meta=meta)
    _await_verification(assessment)
    await session.flush()

    needs = [
        name
        for name in _soap_field_names()
        if getattr(extraction, name).needs_manual_input
    ]
    return {
        "assessmentId": str(assessment_id),
        "needsManualInput": needs,
        "missingFields": list(extraction.missing_fields),
    }


def _soap_field_names() -> list[str]:
    return ["subjective", "objective", "assessment", "plan"]


def _await_verification(assessment: Assessment) -> None:
    """Plan §3: when the extraction pipeline reaches a terminal state the
    assessment awaits the clinician's Verify action (VERIFIED is terminal
    and never regressed)."""
    if assessment.status is AssessmentStatus.IN_PROGRESS:
        assessment.status = AssessmentStatus.AWAITING_VERIFICATION


def _write_extraction(
    assessment: Assessment, extraction: SoapExtraction, *, meta: dict[str, object]
) -> None:
    # by_alias → the camelCase JSONB storage convention (needsManualInput).
    assessment.subjective = extraction.subjective.model_dump(by_alias=True)
    assessment.objective = extraction.objective.model_dump(by_alias=True)
    assessment.assessment = extraction.assessment.model_dump(by_alias=True)
    assessment.plan = extraction.plan.model_dump(by_alias=True)
    assessment.restrictions = [item.model_dump() for item in extraction.restrictions]
    assessment.missing_fields = list(extraction.missing_fields)
    assessment.extraction_meta = meta
