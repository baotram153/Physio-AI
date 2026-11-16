"""Dosage clamping + post-validation unit tests (plan §9 task 7 done-when:
dosage clamping; post-validation rejects non-PUBLISHED exercise IDs)."""

import uuid

import pytest

from app.models.enums import ExerciseStatus
from app.services.plan.clamp import CatalogueExercise, PrescriptionParameters, clamp_plan_items
from app.services.plan.items import PlanDosage, PlanItemData


def _entry(
    *,
    status: ExerciseStatus = ExerciseStatus.PUBLISHED,
    sets: tuple[int, int] = (1, 4),
    reps: tuple[int, int] = (5, 15),
    hold: tuple[int, int] | None = None,
    rest: tuple[int, int] = (30, 120),
    sessions: tuple[int, int] | None = None,
) -> CatalogueExercise:
    return CatalogueExercise(
        exercise_id=uuid.uuid4(),
        name="Exercise",
        status=status,
        version=1,
        parameters=PrescriptionParameters(
            min_sets=sets[0],
            max_sets=sets[1],
            min_reps=reps[0],
            max_reps=reps[1],
            min_hold_seconds=hold[0] if hold else None,
            max_hold_seconds=hold[1] if hold else None,
            min_rest_seconds=rest[0],
            max_rest_seconds=rest[1],
            min_sessions_per_day=sessions[0] if sessions else None,
            max_sessions_per_day=sessions[1] if sessions else None,
        ),
    )


def _proposal(exercise_id: uuid.UUID, **dosage: int) -> PlanItemData:
    return PlanItemData(
        exercise_id=exercise_id,
        dosage=PlanDosage(**dosage),  # type: ignore[arg-type]
        schedule_days=[1, 3, 5],
        rationale="Rationale.",
    )


def _base_dosage() -> dict[str, int]:
    return {"sets": 3, "reps": 10, "rest_seconds": 60}


def test_in_range_dosage_passes_untouched() -> None:
    entry = _entry()
    result = clamp_plan_items([_proposal(entry.exercise_id, **_base_dosage())], [entry])
    assert len(result.items) == 1
    assert result.items[0].dosage.sets == 3
    assert result.items[0].dosage.reps == 10
    assert result.violations == []


def test_over_and_under_dosage_is_clamped_with_violations() -> None:
    entry = _entry(sets=(1, 4), reps=(5, 15), rest=(30, 120))
    result = clamp_plan_items(
        [_proposal(entry.exercise_id, sets=9, reps=2, rest_seconds=300)], [entry]
    )
    (item,) = result.items
    assert item.dosage.sets == 4
    assert item.dosage.reps == 5
    assert item.dosage.rest_seconds == 120
    by_field = {v.field: (v.proposed, v.clamped) for v in result.violations}
    assert by_field["sets"] == (9, 4)
    assert by_field["reps"] == (2, 5)
    assert by_field["rest_seconds"] == (300, 120)
    assert all(v.kind == "dosage_clamped" for v in result.violations)


def test_hold_clamped_when_bounds_exist() -> None:
    entry = _entry(hold=(3, 10))
    result = clamp_plan_items(
        [_proposal(entry.exercise_id, **_base_dosage(), hold_seconds=45)], [entry]
    )
    (item,) = result.items
    assert item.dosage.hold_seconds == 10
    assert result.violations[0].field == "hold_seconds"


def test_hold_removed_when_catalogue_has_no_hold_range() -> None:
    entry = _entry()
    result = clamp_plan_items(
        [_proposal(entry.exercise_id, **_base_dosage(), hold_seconds=30)], [entry]
    )
    (item,) = result.items
    assert item.dosage.hold_seconds is None
    (violation,) = result.violations
    assert violation.field == "hold_seconds"
    assert violation.proposed == 30
    assert violation.clamped is None


def test_sessions_stripped_when_no_range_defined() -> None:
    entry = _entry()
    result = clamp_plan_items(
        [_proposal(entry.exercise_id, **_base_dosage(), sessions_per_day=2)], [entry]
    )
    (item,) = result.items
    assert item.dosage.sessions_per_day is None
    assert result.violations[0].field == "sessions_per_day"


def test_unknown_exercise_id_is_rejected() -> None:
    result = clamp_plan_items(
        [_proposal(uuid.uuid4(), **_base_dosage())], [_entry()]
    )
    assert result.items == []
    (violation,) = result.violations
    assert violation.kind == "unknown_exercise"


@pytest.mark.parametrize("status", [ExerciseStatus.DRAFT, ExerciseStatus.ARCHIVED])
def test_non_published_exercise_ids_are_rejected(status: ExerciseStatus) -> None:
    entry = _entry(status=status)
    result = clamp_plan_items([_proposal(entry.exercise_id, **_base_dosage())], [entry])
    assert result.items == []
    (violation,) = result.violations
    assert violation.kind == "unpublished_exercise"
    assert violation.exercise_id == entry.exercise_id


def test_mixed_catalogue_keeps_only_published() -> None:
    published = _entry()
    draft = _entry(status=ExerciseStatus.DRAFT)
    unknown = uuid.uuid4()
    result = clamp_plan_items(
        [
            _proposal(published.exercise_id, **_base_dosage()),
            _proposal(draft.exercise_id, **_base_dosage()),
            _proposal(unknown, **_base_dosage()),
        ],
        [published, draft],
    )
    assert [item.exercise_id for item in result.items] == [published.exercise_id]
    kinds = sorted(v.kind for v in result.violations)
    assert kinds == ["unknown_exercise", "unpublished_exercise"]


def test_duplicate_exercise_ids_are_rejected() -> None:
    """A plan must not contain the same exercise twice — the diff is keyed
    by exercise ID, duplicates would silently collapse."""
    entry = _entry()
    result = clamp_plan_items(
        [
            _proposal(entry.exercise_id, **_base_dosage()),
            _proposal(entry.exercise_id, **_base_dosage()),
        ],
        [entry],
    )
    assert len(result.items) == 1
    (violation,) = result.violations
    assert violation.kind == "duplicate_exercise"
    assert violation.exercise_id == entry.exercise_id


def test_items_are_normalized_not_mutated() -> None:
    entry = _entry()
    # 20 is within the AI schema's sanity cap but outside this catalogue's
    # bounds — clamping's job (values beyond the sanity cap are rejected by
    # schema validation and trigger the retry/needsManualInput path instead).
    proposal = _proposal(entry.exercise_id, sets=20, **{"reps": 10, "rest_seconds": 60})
    result = clamp_plan_items([proposal], [entry])
    assert proposal.dosage.sets == 20
    assert result.items[0].dosage.sets == 4
    assert result.items[0] is not proposal
