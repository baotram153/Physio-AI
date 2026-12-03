"""Mock-mode helpers (plan §4).

When `is_mock_mode()` is true every AI path resolves from the typed fixtures
after a deliberate ~1.5s delay — degraded results, never errors — so the
entire flow is demoable before the gateway key exists. Fixture plan items
carry placeholder exercise UUIDs; `reconcile_fixture_items` maps them onto
real PUBLISHED catalogue exercises so mock results survive post-validation
against the actual database.
"""

import uuid
from collections.abc import Iterator, Sequence

from app.ai.config import mock_job_delay
from app.ai.schemas import PlanItemProposal
from app.services.plan.clamp import CatalogueExercise

__all__ = ["FIXTURE_EXERCISE_HINTS", "mock_job_delay", "reconcile_fixture_items"]

# Fixture placeholder ID → the seeded catalogue exercise (scripts/seed_data.py,
# plan Appendix B) the fixture item's rationale and dosage were written for.
# Without it, mock plans pick whatever sorts first alphabetically — shoulder
# and neck exercises in a knee programme. Kept out of the fixtures themselves
# so they stay validated by the unchanged AI contract models.
FIXTURE_EXERCISE_HINTS: dict[uuid.UUID, str] = {
    # Progressive quadriceps loading.
    uuid.UUID("11111111-1111-4111-8111-111111111111"): "Mini squats (0–45°)",  # noqa: RUF001
    # Gluteal / hip strengthening.
    uuid.UUID("22222222-2222-4222-8222-222222222222"): "Glute bridge",
    # Low-load step-down practice.
    uuid.UUID("33333333-3333-4333-8333-333333333333"): "Step-ups (low box)",
    # Isometric quad hold (30s hold).
    uuid.UUID("44444444-4444-4444-8444-444444444444"): "Wall sits",
    # Low-load warm-up.
    uuid.UUID("55555555-5555-4555-8555-555555555555"): "Heel raises",
}


def reconcile_fixture_items(
    items: Sequence[PlanItemProposal],
    published: Sequence[CatalogueExercise],
) -> list[PlanItemProposal]:
    """Replace placeholder exercise IDs with real PUBLISHED exercises.

    Deterministic: an item whose hinted exercise (FIXTURE_EXERCISE_HINTS) is
    published gets it; the rest take the remaining published exercises in
    the given (name) order. Overflow items are dropped rather than reusing an
    exercise — a plan must not contain the same exercise twice (the diff is
    keyed by exercise ID). Raises when the catalogue is empty — a mock draft
    needs at least one published exercise to be meaningful.
    """
    if not published:
        raise ValueError("no published exercises available for mock reconciliation")

    by_name = {entry.name: entry for entry in published}
    used: set[uuid.UUID] = set()
    hinted: list[CatalogueExercise | None] = []
    for item in items:
        hint = FIXTURE_EXERCISE_HINTS.get(item.exercise_id)
        match = by_name.get(hint) if hint is not None else None
        if match is not None and match.exercise_id not in used:
            used.add(match.exercise_id)
            hinted.append(match)
        else:
            hinted.append(None)

    def _unused() -> Iterator[CatalogueExercise]:
        for entry in published:
            if entry.exercise_id not in used:
                used.add(entry.exercise_id)
                yield entry

    fallback = _unused()
    reconciled: list[PlanItemProposal] = []
    for item, match in zip(items, hinted, strict=True):
        target = match if match is not None else next(fallback, None)
        if target is None:
            continue
        reconciled.append(item.model_copy(update={"exercise_id": target.exercise_id}))
    return reconciled
