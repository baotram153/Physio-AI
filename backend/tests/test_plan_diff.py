"""Plan diff unit tests (plan §9 task 7 done-when: diff computation,
item- and field-level)."""

import uuid

from app.services.plan.diff import compute_plan_diff
from app.services.plan.items import PlanDosage, PlanItemData


def _item(
    exercise_id: uuid.UUID,
    *,
    sets: int = 3,
    reps: int = 12,
    hold: int | None = None,
    rest: int = 60,
    sessions: int | None = None,
    days: tuple[int, ...] = (1, 3, 5),
    rationale: str = "Strengthen the target region.",
) -> PlanItemData:
    return PlanItemData(
        exercise_id=exercise_id,
        dosage=PlanDosage(
            sets=sets, reps=reps, hold_seconds=hold, rest_seconds=rest,
            sessions_per_day=sessions,
        ),
        schedule_days=list(days),
        rationale=rationale,
    )


def test_diff_empty_plans() -> None:
    diff = compute_plan_diff([], [])
    assert diff.items == []
    assert diff.counts.added == diff.counts.removed == 0
    assert diff.counts.changed == diff.counts.unchanged == 0


def test_diff_item_level_added_removed_unchanged() -> None:
    kept = uuid.uuid4()
    gone = uuid.uuid4()
    new = uuid.uuid4()
    diff = compute_plan_diff(
        [_item(kept), _item(gone)],
        [_item(kept), _item(new)],
    )
    by_id = {item.exercise_id: item for item in diff.items}
    assert by_id[kept].change == "unchanged"
    assert by_id[kept].fields == []
    assert by_id[gone].change == "removed"
    assert by_id[new].change == "added"
    assert diff.counts.model_dump() == {"added": 1, "removed": 1, "changed": 0, "unchanged": 1}


def test_diff_field_level_dosage_changes_old_to_new() -> None:
    exercise = uuid.uuid4()
    diff = compute_plan_diff(
        [_item(exercise, sets=3, reps=12, hold=5, rest=60)],
        [_item(exercise, sets=4, reps=10, hold=5, rest=90)],
    )
    (change,) = diff.items
    assert change.change == "changed"
    fields = {f.field: (f.old, f.new) for f in change.fields}
    assert fields["dosage.sets"] == (3, 4)
    assert fields["dosage.reps"] == (12, 10)
    assert fields["dosage.rest_seconds"] == (60, 90)
    assert "dosage.hold_seconds" not in fields  # unchanged
    assert diff.counts.changed == 1


def test_diff_schedule_days_order_insensitive() -> None:
    exercise = uuid.uuid4()
    diff = compute_plan_diff(
        [_item(exercise, days=(1, 3, 5))],
        [_item(exercise, days=(5, 1, 3))],
    )
    assert diff.items[0].change == "unchanged"


def test_diff_schedule_days_change_detected() -> None:
    exercise = uuid.uuid4()
    diff = compute_plan_diff(
        [_item(exercise, days=(1, 3, 5))],
        [_item(exercise, days=(1, 3, 4, 5))],
    )
    (change,) = diff.items
    assert change.change == "changed"
    (field,) = change.fields
    assert field.field == "schedule_days"
    assert sorted(field.old) == [1, 3, 5]
    assert sorted(field.new) == [1, 3, 4, 5]


def test_diff_rationale_change() -> None:
    exercise = uuid.uuid4()
    diff = compute_plan_diff(
        [_item(exercise, rationale="Old rationale.")],
        [_item(exercise, rationale="New rationale.")],
    )
    (change,) = diff.items
    assert change.change == "changed"
    assert change.fields[0].field == "rationale"
    assert change.fields[0].old == "Old rationale."
    assert change.fields[0].new == "New rationale."


def test_diff_carries_exercise_names() -> None:
    exercise = uuid.uuid4()
    diff = compute_plan_diff(
        [_item(exercise)], [_item(exercise)], exercise_names={exercise: "Glute bridge"}
    )
    assert diff.items[0].exercise_name == "Glute bridge"
