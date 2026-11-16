"""LLM-output validation (plan §4): untrusted input, Pydantic-validated.

Every gateway payload is parsed against the AI Pydantic schemas. On schema
failure the call is retried exactly once; a second failure does not error —
it degrades to a `needsManualInput` fallback the clinician fills manually
(spec: missing info → manual fill / clarification request).
"""

from collections.abc import Awaitable, Callable

from pydantic import BaseModel, ValidationError

from app.ai.schemas import SoapExtraction, SoapField

# Retry once on schema failure (plan §4).
MAX_PARSE_ATTEMPTS = 2

# Per-field confidence below this marks the field needsManualInput.
MIN_CONFIDENCE = 0.6

RawProducer = Callable[[], Awaitable[dict[str, object]]]


async def parse_with_retry[ModelT: BaseModel](
    fetch: RawProducer, model: type[ModelT]
) -> ModelT | None:
    """Parse gateway output against `model`, retrying once on schema
    failure. Returns None when both attempts fail schema validation — the
    caller then degrades to its needsManualInput fallback."""
    for _ in range(MAX_PARSE_ATTEMPTS):
        raw = await fetch()
        try:
            return model.model_validate(raw)
        except ValidationError:
            continue
    return None


def apply_confidence_threshold(
    extraction: SoapExtraction, threshold: float = MIN_CONFIDENCE
) -> SoapExtraction:
    """Mark every SOAP field whose confidence is below `threshold` as
    needing manual input, and keep `missing_fields` consistent: every field
    needing manual input — flagged here or already flagged — is listed, so
    the clarification banner and the gate agree (plan §4)."""
    updated = extraction.model_copy(deep=True)
    needs: set[str] = set()
    for name in ("subjective", "objective", "assessment", "plan"):
        field = getattr(updated, name)
        if field.confidence < threshold and not field.needs_manual_input:
            setattr(
                updated,
                name,
                field.model_copy(update={"needs_manual_input": True}),
            )
        if getattr(updated, name).needs_manual_input:
            needs.add(name)
    merged = list(dict.fromkeys([*updated.missing_fields, *sorted(needs)]))
    return updated.model_copy(update={"missing_fields": merged})


def manual_fallback_extraction() -> SoapExtraction:
    """The graceful degradation when extraction cannot be validated at all:
    every SOAP field is present, empty, and marked needsManualInput."""

    def _field() -> SoapField:
        return SoapField(content="", confidence=0.0, needs_manual_input=True)

    return SoapExtraction(
        subjective=_field(),
        objective=_field(),
        assessment=_field(),
        plan=_field(),
        restrictions=[],
        missing_fields=["subjective", "objective", "assessment", "plan"],
    )
