"""AI output-validation unit tests (plan §9 task 7 done-when: AI schema
validation — valid / invalid / needsManualInput)."""

from collections.abc import Awaitable

import pytest

from app.ai.fixtures import mock_soap_extraction
from app.ai.prompts import PROMPT_NAMES, load_prompt
from app.ai.schemas import PlanDraft, SoapExtraction
from app.ai.validate import (
    MIN_CONFIDENCE,
    apply_confidence_threshold,
    manual_fallback_extraction,
    parse_with_retry,
)


def _coro(value: object) -> Awaitable[object]:
    async def _fetch() -> object:
        return value

    return _fetch()


async def test_valid_payload_parses_first_try() -> None:
    raw = mock_soap_extraction().model_dump()
    parsed = await parse_with_retry(lambda: _coro(raw), SoapExtraction)
    assert isinstance(parsed, SoapExtraction)
    assert parsed.subjective.confidence == raw["subjective"]["confidence"]


async def test_invalid_then_valid_retries_once() -> None:
    raw = mock_soap_extraction().model_dump()
    calls: list[int] = []

    async def fetch() -> dict[str, object]:
        calls.append(1)
        if len(calls) == 1:
            return {"subjective": {}}  # schema-invalid
        return raw  # type: ignore[return-value]

    parsed = await parse_with_retry(fetch, SoapExtraction)
    assert parsed is not None
    assert len(calls) == 2


async def test_invalid_twice_returns_none_for_needs_manual_fallback() -> None:
    async def fetch() -> dict[str, object]:
        return {"unexpected": True}

    assert await parse_with_retry(fetch, SoapExtraction) is None


async def test_valid_plan_draft_parses() -> None:
    from app.ai.fixtures import mock_plan_draft

    parsed = await parse_with_retry(
        lambda: _coro(mock_plan_draft().model_dump()), PlanDraft
    )
    assert parsed is not None and parsed.items


def test_low_confidence_fields_flagged_needs_manual_input() -> None:
    extraction = mock_soap_extraction()
    flagged = apply_confidence_threshold(extraction)
    assert flagged.objective.needs_manual_input is True
    assert "objective" in flagged.missing_fields


def test_confident_fields_untouched() -> None:
    extraction = mock_soap_extraction()
    flagged = apply_confidence_threshold(extraction)
    assert flagged.subjective.needs_manual_input is False
    assert flagged.subjective.confidence == extraction.subjective.confidence


def test_threshold_boundary_is_inclusive_pass() -> None:
    extraction = manual_fallback_extraction()
    extraction = extraction.model_copy(
        update={
            "subjective": extraction.subjective.model_copy(
                update={
                    "content": "ok",
                    "confidence": MIN_CONFIDENCE,
                    "needs_manual_input": False,
                }
            )
        }
    )
    flagged = apply_confidence_threshold(extraction)
    assert flagged.subjective.needs_manual_input is False


def test_manual_fallback_marks_every_field() -> None:
    fallback = manual_fallback_extraction()
    for name in ("subjective", "objective", "assessment", "plan"):
        field = getattr(fallback, name)
        assert field.needs_manual_input is True
        assert field.content == ""
    assert set(fallback.missing_fields) == {"subjective", "objective", "assessment", "plan"}


@pytest.mark.parametrize("name", PROMPT_NAMES)
def test_versioned_prompts_load(name: str) -> None:
    prompt = load_prompt(name)
    assert "JSON" in prompt
    assert len(prompt) > 200


def test_unknown_prompt_rejected() -> None:
    with pytest.raises(KeyError):
        load_prompt("does_not_exist")
