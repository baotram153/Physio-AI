"""Unit tests for the CarePlan state machine (plan §3.1, §9 task 8)."""

import pytest

from app.models.enums import CarePlanStatus
from app.services.plan.state_machine import (
    InvalidPlanTransitionError,
    can_transition,
    is_live,
    transition,
)


def test_happy_path_lifecycle() -> None:
    status = CarePlanStatus.DRAFT
    status = transition(status, "GENERATE_DRAFT")
    assert status is CarePlanStatus.PENDING_REVIEW
    status = transition(status, "SUBMIT_CHANGES")
    assert status is CarePlanStatus.CHANGES_REQUESTED
    status = transition(status, "REVISION_APPLIED")
    assert status is CarePlanStatus.PENDING_REVIEW
    status = transition(status, "APPROVE")
    assert status is CarePlanStatus.APPROVED
    status = transition(status, "PAUSE")
    assert status is CarePlanStatus.PAUSED
    status = transition(status, "RESUME")
    assert status is CarePlanStatus.APPROVED
    status = transition(status, "ARCHIVE")
    assert status is CarePlanStatus.ARCHIVED


def test_manual_builder_save_moves_draft_to_pending_review() -> None:
    assert (
        transition(CarePlanStatus.DRAFT, "SAVE_ITEMS") is CarePlanStatus.PENDING_REVIEW
    )
    assert (
        transition(CarePlanStatus.CHANGES_REQUESTED, "SAVE_ITEMS")
        is CarePlanStatus.PENDING_REVIEW
    )


def test_regeneration_is_allowed_from_review_states() -> None:
    for status in (
        CarePlanStatus.DRAFT,
        CarePlanStatus.PENDING_REVIEW,
        CarePlanStatus.CHANGES_REQUESTED,
    ):
        assert transition(status, "GENERATE_DRAFT") is CarePlanStatus.PENDING_REVIEW


def test_terminal_and_illegal_transitions_raise() -> None:
    with pytest.raises(InvalidPlanTransitionError):
        transition(CarePlanStatus.APPROVED, "GENERATE_DRAFT")
    with pytest.raises(InvalidPlanTransitionError):
        transition(CarePlanStatus.DRAFT, "APPROVE")
    with pytest.raises(InvalidPlanTransitionError):
        transition(CarePlanStatus.ARCHIVED, "APPROVE")
    with pytest.raises(InvalidPlanTransitionError):
        transition(CarePlanStatus.PAUSED, "PAUSE")
    with pytest.raises(InvalidPlanTransitionError):
        transition(CarePlanStatus.DRAFT, "nonsense-event")


def test_can_transition_matches_transition() -> None:
    for event, table in {
        "GENERATE_DRAFT": (
            CarePlanStatus.DRAFT,
            CarePlanStatus.PENDING_REVIEW,
            CarePlanStatus.CHANGES_REQUESTED,
        ),
        "APPROVE": (
            CarePlanStatus.PENDING_REVIEW,
            CarePlanStatus.CHANGES_REQUESTED,
        ),
        "PAUSE": (CarePlanStatus.APPROVED,),
    }.items():
        for status in CarePlanStatus:
            assert can_transition(status, event) == (status in table)


def test_is_live() -> None:
    assert is_live(CarePlanStatus.DRAFT)
    assert is_live(CarePlanStatus.APPROVED)
    assert is_live(CarePlanStatus.PAUSED)
    assert not is_live(CarePlanStatus.ARCHIVED)
