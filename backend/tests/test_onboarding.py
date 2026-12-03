"""Onboarding domain-logic unit tests (plan §9 task 5 done-when: skipped
fields populate missingFields; status transitions; resumable steps).

Pure functions, no DB — plan §10.
"""

import pytest

from app.models.enums import OnboardingStatus
from app.schemas.patient import STEP_REQUESTS
from app.services.onboarding import (
    DATA_STEPS,
    WIZARD_STEPS,
    compute_missing_fields,
    compute_onboarding_status,
    merge_step,
    next_unsaved_step,
    step_is_empty,
    wizard_finished,
)

ALL_STEPS = list(DATA_STEPS)

EMPTY_SNAPSHOT = {
    "profile": {},
    "history": {},
    "goals": {},
    "practical_limitations": {},
    "previous_exercise_history": {},
}

FULL_SNAPSHOT = {
    "profile": {"preferred_name": "Maya"},
    "history": {
        "structured": {"conditions": ["ACL reconstruction"], "surgeries": [], "medications": []},
        "free_text": "Surgery 6 weeks ago.",
    },
    "goals": {"chips": ["Return to football"], "free_text": ""},
    "practical_limitations": {"items": ["Desk job"], "free_text": ""},
    "previous_exercise_history": {"experiences": ["Stationary cycling"], "free_text": ""},
}


def test_wizard_steps_are_ordered_per_plan() -> None:
    assert WIZARD_STEPS == ("intro", "policy", "profile", "history", "goals", "experience")


def test_step_request_models_cover_every_data_step() -> None:
    assert tuple(STEP_REQUESTS) == DATA_STEPS


def test_missing_fields_lists_every_unsaved_step() -> None:
    assert compute_missing_fields(saved_steps=[], snapshot=EMPTY_SNAPSHOT) == list(
        DATA_STEPS
    )


def test_missing_fields_excludes_saved_non_empty_steps() -> None:
    missing = compute_missing_fields(saved_steps=ALL_STEPS, snapshot=FULL_SNAPSHOT)
    assert missing == []


def test_skipped_step_saved_empty_still_counts_missing() -> None:
    snapshot = dict(FULL_SNAPSHOT)
    snapshot["goals"] = {"chips": [], "free_text": "  "}
    missing = compute_missing_fields(saved_steps=ALL_STEPS, snapshot=snapshot)
    assert missing == ["goals"]


def test_whitespace_only_content_counts_as_empty() -> None:
    snapshot = dict(FULL_SNAPSHOT)
    snapshot["previous_exercise_history"] = {
        "experiences": ["  "],
        "free_text": "\t",
    }
    assert step_is_empty("experience", snapshot)


@pytest.mark.parametrize("step", list(DATA_STEPS))
def test_step_emptiness_on_blank_snapshot(step: str) -> None:
    assert step_is_empty(step, EMPTY_SNAPSHOT)


def test_history_step_counts_limitations_as_content() -> None:
    snapshot = dict(EMPTY_SNAPSHOT)
    snapshot["practical_limitations"] = {"items": ["No gym access"], "free_text": ""}
    assert not step_is_empty("history", snapshot)


def test_status_completes_only_with_all_steps_and_consent() -> None:
    args = {"missing_fields": []}
    assert compute_onboarding_status(
        **args, consent_accepted=True
    ) is OnboardingStatus.COMPLETED
    assert compute_onboarding_status(
        **args, consent_accepted=False
    ) is OnboardingStatus.IN_PROGRESS


def test_status_stays_in_progress_with_missing_fields() -> None:
    assert (
        compute_onboarding_status(missing_fields=["goals"], consent_accepted=True)
        is OnboardingStatus.IN_PROGRESS
    )


def test_resume_starts_at_intro_for_fresh_patient() -> None:
    assert next_unsaved_step([], consent_accepted=False) == "intro"


def test_resume_lands_on_policy_without_consent() -> None:
    assert next_unsaved_step(["profile"], consent_accepted=False) == "policy"


def test_resume_lands_on_first_unsaved_data_step() -> None:
    assert next_unsaved_step(["profile", "history"], consent_accepted=True) == "goals"


def test_resume_at_end_when_everything_saved() -> None:
    assert next_unsaved_step(ALL_STEPS, consent_accepted=True) == "experience"


def test_merge_step_replaces_lists_and_scalars_but_merges_dicts() -> None:
    existing = {"structured": {"conditions": ["old"], "surgeries": ["kept"]}, "free_text": "a"}
    incoming = {"structured": {"conditions": ["new"]}, "free_text": "b"}
    merged = merge_step(existing, incoming)
    assert merged == {
        "structured": {"conditions": ["new"], "surgeries": ["kept"]},
        "free_text": "b",
    }


def test_merge_step_does_not_mutate_inputs() -> None:
    existing = {"free_text": "original"}
    merge_step(existing, {"free_text": "changed"})
    assert existing == {"free_text": "original"}


def test_wizard_finishes_when_every_step_was_visited_even_if_skipped() -> None:
    # Skipped steps stay in missing_fields as clarification requests, but
    # they must not lock the patient in the wizard (plan §5, §6.2).
    assert wizard_finished(DATA_STEPS, consent_accepted=True)
    assert not wizard_finished(DATA_STEPS, consent_accepted=False)
    assert not wizard_finished(DATA_STEPS[:-1], consent_accepted=True)
    assert not wizard_finished([], consent_accepted=True)
