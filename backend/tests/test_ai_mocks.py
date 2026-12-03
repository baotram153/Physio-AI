"""Mock-mode fixture reconciliation (plan §4): fixture plan items land on the
catalogue exercises they were written for, not on whatever sorts first."""

import uuid

import pytest
from scripts import seed_data

from app.ai.fixtures import mock_plan_draft, mock_plan_revision
from app.ai.mocks import FIXTURE_EXERCISE_HINTS, reconcile_fixture_items
from app.ai.schemas import PlanItemProposal
from app.models.enums import ExerciseStatus
from app.services.plan.clamp import CatalogueExercise, PrescriptionParameters


def _entry(name: str) -> CatalogueExercise:
    return CatalogueExercise(
        exercise_id=uuid.uuid4(),
        name=name,
        status=ExerciseStatus.PUBLISHED,
        version=1,
        parameters=PrescriptionParameters(
            min_sets=1,
            max_sets=4,
            min_reps=5,
            max_reps=15,
            min_hold_seconds=None,
            max_hold_seconds=None,
            min_rest_seconds=30,
            max_rest_seconds=120,
            min_sessions_per_day=None,
            max_sessions_per_day=None,
        ),
    )


def _seeded_catalogue() -> list[CatalogueExercise]:
    names = sorted(str(row["name"]) for row in seed_data.EXERCISES)
    return [_entry(name) for name in names]


def _names(
    items: list[PlanItemProposal], catalogue: list[CatalogueExercise]
) -> list[str]:
    by_id = {entry.exercise_id: entry.name for entry in catalogue}
    return [by_id[item.exercise_id] for item in items]


def test_every_hint_names_a_seeded_exercise() -> None:
    seeded = {str(row["name"]) for row in seed_data.EXERCISES}
    assert set(FIXTURE_EXERCISE_HINTS.values()) <= seeded


def test_draft_lands_on_the_intended_knee_exercises() -> None:
    catalogue = _seeded_catalogue()
    items = reconcile_fixture_items(mock_plan_draft().items, catalogue)
    assert _names(items, catalogue) == [
        "Mini squats (0–45°)",  # noqa: RUF001
        "Glute bridge",
        "Step-ups (low box)",
    ]


def test_revision_keeps_shared_items_on_the_same_exercises() -> None:
    """Items the draft and revision share map identically, so the mock diff
    reads as changed/unchanged rather than remove-everything/add-everything."""
    catalogue = _seeded_catalogue()
    draft = _names(reconcile_fixture_items(mock_plan_draft().items, catalogue), catalogue)
    revision = _names(
        reconcile_fixture_items(mock_plan_revision().items, catalogue), catalogue
    )
    assert revision[:2] == draft[:2]
    assert revision[2:] == ["Wall sits", "Heel raises"]


def test_unknown_catalogue_falls_back_to_name_order_without_duplicates() -> None:
    catalogue = [_entry("Alpha"), _entry("Bravo")]
    items = reconcile_fixture_items(mock_plan_revision().items, catalogue)
    # Four fixture items, two exercises: overflow is dropped, never reused.
    assert _names(items, catalogue) == ["Alpha", "Bravo"]


def test_partial_catalogue_mixes_hints_and_fallback() -> None:
    catalogue = [_entry("Aardvark stretch"), _entry("Glute bridge")]
    items = reconcile_fixture_items(mock_plan_draft().items, catalogue)
    # Item 2 keeps its hinted exercise; item 1 takes the first unused one.
    assert _names(items, catalogue) == ["Aardvark stretch", "Glute bridge"]


def test_empty_catalogue_raises() -> None:
    with pytest.raises(ValueError):
        reconcile_fixture_items(mock_plan_draft().items, [])
