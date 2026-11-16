"""Mock-mode helpers (plan §4).

When `is_mock_mode()` is true every AI path resolves from the typed fixtures
after a deliberate ~1.5s delay — degraded results, never errors — so the
entire flow is demoable before the gateway key exists. Fixture plan items
carry placeholder exercise UUIDs; `reconcile_fixture_items` maps them onto
real PUBLISHED catalogue exercises (deterministic order) so mock results
survive post-validation against the actual database.
"""

from collections.abc import Sequence

from app.ai.config import mock_job_delay
from app.ai.schemas import PlanItemProposal
from app.services.plan.clamp import CatalogueExercise

__all__ = ["mock_job_delay", "reconcile_fixture_items"]


def reconcile_fixture_items(
    items: Sequence[PlanItemProposal],
    published: Sequence[CatalogueExercise],
) -> list[PlanItemProposal]:
    """Replace placeholder exercise IDs with real PUBLISHED exercises.

    Deterministic: fixture item i maps to published[i], in name order.
    Overflow items are dropped rather than reusing an exercise — a plan must
    not contain the same exercise twice (the diff is keyed by exercise ID).
    Raises when the catalogue is empty — a mock draft needs at least one
    published exercise to be meaningful.
    """
    if not published:
        raise ValueError("no published exercises available for mock reconciliation")
    return [
        item.model_copy(update={"exercise_id": published[i].exercise_id})
        for i, item in enumerate(items)
        if i < len(published)
    ]
