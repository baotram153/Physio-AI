"""Real-mode prompt payload contract tests (plan §4: the model must receive
the catalogue's IDs and prescription bounds — compact metadata)."""

import uuid

from app.ai.jobs.plan_persistence import compact_catalogue
from app.models import Exercise
from app.models.enums import ExerciseStatus


def _exercise_row(
    *, name: str, hold: tuple[int, int] | None = (3, 10)
) -> Exercise:
    return Exercise(
        id=uuid.uuid4(),
        name=name,
        category="Knee",
        body_regions=["knee"],
        instructions=["Do the thing."],
        illustration_key="hinge",
        equipment=[],
        precautions=["Stop on pain."],
        evidence_references=["Mock protocol M-01"],
        min_sets=1,
        max_sets=4,
        min_reps=5,
        max_reps=10,
        min_hold_seconds=hold[0] if hold else None,
        max_hold_seconds=hold[1] if hold else None,
        min_rest_seconds=30,
        max_rest_seconds=120,
        status=ExerciseStatus.PUBLISHED,
        version=1,
    )


def test_compact_catalogue_carries_ids_and_bounds() -> None:
    rows = [_exercise_row(name="Glute bridge"), _exercise_row(name="Dead bug")]
    context = compact_catalogue(rows)
    entries = context["publishedExercises"]
    assert isinstance(entries, list) and len(entries) == 2
    first = entries[0]
    # The prompt instructs the model to reference exercises by id — the id
    # must be present (and be a valid UUID string).
    uuid.UUID(first["id"])  # type: ignore[arg-type]
    # The prompt instructs the model to stay within prescription bounds —
    # the bounds must be present.
    prescription = first["prescription"]
    assert prescription["sets"] == [1, 4]  # type: ignore[index]
    assert prescription["reps"] == [5, 10]  # type: ignore[index]
    assert prescription["holdSeconds"] == [3, 10]  # type: ignore[index]
    assert prescription["restSeconds"] == [30, 120]  # type: ignore[index]
    assert first["bodyRegions"] == ["knee"]  # type: ignore[index]
    assert first["precautions"] == ["Stop on pain."]  # type: ignore[index]


def test_compact_catalogue_omits_hold_when_unbounded() -> None:
    row = _exercise_row(name="Cat-camel", hold=None)
    (entry,) = compact_catalogue([row])["publishedExercises"]  # type: ignore[index]
    assert entry["prescription"]["holdSeconds"] is None  # type: ignore[index]
