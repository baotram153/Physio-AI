"""Server-side plan diff computation (plan §4 diff semantics).

Diffs are ALWAYS computed here — never by the LLM and never by the UI — and
stored on the `PlanRevision` row. Item-level: `added | removed | unchanged |
changed`, keyed by exercise ID. Field-level within changed items: dosage
(sets/reps/hold/rest/frequency), schedule days, rationale — each reported as
`old → new`. Pure — no DB/FastAPI/AI imports.
"""

import uuid
from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel, Field

from app.services.plan.items import PlanDosage, PlanItemData

ItemChangeType = Literal["added", "removed", "changed", "unchanged"]

# Every compared field, in display order. `dosage.*` fields come from the
# canonical PlanDosage; schedule and prose from PlanItemData.
DIFF_FIELDS: tuple[str, ...] = (
    "dosage.sets",
    "dosage.reps",
    "dosage.hold_seconds",
    "dosage.rest_seconds",
    "dosage.sessions_per_day",
    "schedule_days",
    "rationale",
)


class FieldChange(BaseModel):
    field: str
    old: object = None
    new: object = None


class ItemChange(BaseModel):
    exercise_id: uuid.UUID
    exercise_name: str | None = None
    change: ItemChangeType
    fields: list[FieldChange] = Field(default_factory=list)


class DiffCounts(BaseModel):
    added: int = 0
    removed: int = 0
    changed: int = 0
    unchanged: int = 0


class PlanDiff(BaseModel):
    items: list[ItemChange] = Field(default_factory=list)
    counts: DiffCounts = Field(default_factory=DiffCounts)


def _dosage_value(dosage: PlanDosage, field: str) -> object:
    leaf = field.split(".", 1)[1]
    return getattr(dosage, leaf)


def _item_value(item: PlanItemData, field: str) -> object:
    if field.startswith("dosage."):
        return _dosage_value(item.dosage, field)
    return getattr(item, field)


def _field_differs(field: str, old: object, new: object) -> bool:
    if field == "schedule_days":
        # A weekly day-set is order-insensitive.
        old_days = old if isinstance(old, list) else []
        new_days = new if isinstance(new, list) else []
        return sorted(old_days) != sorted(new_days)
    return old != new


def compute_plan_diff(
    previous: Sequence[PlanItemData],
    current: Sequence[PlanItemData],
    *,
    exercise_names: Mapping[uuid.UUID, str] | None = None,
) -> PlanDiff:
    """Diff two item sets keyed by exercise ID (plan §4)."""
    names = exercise_names or {}
    previous_by_id = {item.exercise_id: item for item in previous}
    current_by_id = {item.exercise_id: item for item in current}

    changes: list[ItemChange] = []
    for exercise_id in previous_by_id.keys() | current_by_id.keys():
        old_item = previous_by_id.get(exercise_id)
        new_item = current_by_id.get(exercise_id)
        if old_item is None and new_item is not None:
            changes.append(
                ItemChange(
                    exercise_id=exercise_id,
                    exercise_name=names.get(exercise_id),
                    change="added",
                )
            )
        elif new_item is None and old_item is not None:
            changes.append(
                ItemChange(
                    exercise_id=exercise_id,
                    exercise_name=names.get(exercise_id),
                    change="removed",
                )
            )
        else:
            assert old_item is not None and new_item is not None
            field_changes = [
                FieldChange(
                    field=field,
                    old=_item_value(old_item, field),
                    new=_item_value(new_item, field),
                )
                for field in DIFF_FIELDS
                if _field_differs(
                    field,
                    _item_value(old_item, field),
                    _item_value(new_item, field),
                )
            ]
            changes.append(
                ItemChange(
                    exercise_id=exercise_id,
                    exercise_name=names.get(exercise_id),
                    change="changed" if field_changes else "unchanged",
                    fields=field_changes,
                )
            )

    counts = DiffCounts(
        added=sum(1 for c in changes if c.change == "added"),
        removed=sum(1 for c in changes if c.change == "removed"),
        changed=sum(1 for c in changes if c.change == "changed"),
        unchanged=sum(1 for c in changes if c.change == "unchanged"),
    )
    return PlanDiff(items=changes, counts=counts)
