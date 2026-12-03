"""Feedback-sheet request validation (plan §6.2 feedback sheet, §3 Feedback)."""

import pytest
from pydantic import ValidationError

from app.models.enums import FeedbackBarrierType, FeedbackCompletion, SymptomResponse
from app.schemas.patient_app import FeedbackLogRequest


def test_full_session_keeps_its_details() -> None:
    body = FeedbackLogRequest.model_validate(
        {
            "completion": "FULL",
            "sets_done": 3,
            "reps_done": 12,
            "difficulty": 3,
            "symptom_response": "WORSE",
            "symptom_onset": "AFTER",
            "symptom_duration": "HOURS",
            "barriers": [{"type": "PAIN", "note": "Sharp at the end of range"}],
            "note": "  Felt OK overall  ",
        }
    )
    assert body.completion is FeedbackCompletion.FULL
    assert (body.sets_done, body.reps_done, body.difficulty) == (3, 12, 3)
    assert body.symptom_response is SymptomResponse.WORSE
    assert body.symptom_onset is not None and body.symptom_duration is not None
    assert body.barriers[0].type is FeedbackBarrierType.PAIN
    assert body.note == "Felt OK overall"


def test_skipped_session_drops_sets_reps_and_difficulty() -> None:
    body = FeedbackLogRequest.model_validate(
        {"completion": "SKIPPED", "sets_done": 2, "reps_done": 8, "difficulty": 4}
    )
    assert (body.sets_done, body.reps_done, body.difficulty) == (None, None, None)


@pytest.mark.parametrize("response", [None, "NONE"])
def test_symptom_timing_requires_symptoms(response: str | None) -> None:
    body = FeedbackLogRequest.model_validate(
        {
            "completion": "FULL",
            "symptom_response": response,
            "symptom_onset": "DURING",
            "symptom_duration": "MINUTES",
        }
    )
    assert body.symptom_onset is None
    assert body.symptom_duration is None


def test_blank_note_is_absent() -> None:
    assert FeedbackLogRequest.model_validate({"completion": "FULL", "note": "   "}).note is None


@pytest.mark.parametrize(
    "payload",
    [
        {"completion": "DONE"},
        {"completion": "FULL", "difficulty": 0},
        {"completion": "FULL", "difficulty": 6},
        {"completion": "FULL", "sets_done": -1},
        {"completion": "FULL", "reps_done": 101},
        {"completion": "FULL", "symptom_response": "TERRIBLE"},
        {"completion": "FULL", "barriers": [{"type": "WEATHER"}]},
        {"completion": "FULL", "barriers": [{"type": "TIME"}, {"type": "TIME"}]},
        {"completion": "FULL", "note": "x" * 2001},
    ],
)
def test_invalid_feedback_is_rejected(payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        FeedbackLogRequest.model_validate(payload)


def test_client_supplied_date_is_ignored() -> None:
    # The patient-local day is computed server-side; a client-sent date never
    # reaches the model, so it can't be trusted by accident.
    body = FeedbackLogRequest.model_validate({"completion": "FULL", "date": "1999-01-01"})
    assert "date" not in body.model_dump()
