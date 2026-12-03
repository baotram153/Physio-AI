"""CarePlan status state machine (plan §3.1, §9 task 8).

Transitions are enforced by this pure module — invoked by the API service
layer (and the AI jobs that complete a generation/revision), it is the only
path to a CarePlan status change.

    DRAFT → PENDING_REVIEW → (CHANGES_REQUESTED ↔ revision loop) → APPROVED
    → (PAUSED ↔ APPROVED) → ARCHIVED (superseded)

Events:

- ``GENERATE_DRAFT``    — an AI draft job succeeded (first generation or
                          re-generation of a not-yet-approved plan).
- ``SUBMIT_CHANGES``    — the clinician submits a natural-language revision
                          prompt (alternative flow 6).
- ``REVISION_APPLIED``  — an AI revision job succeeded.
- ``SAVE_ITEMS``        — a clinician manual-builder / inline edit saved.
- ``APPROVE``           — the clinician approves (archives any previously
                          approved plan of the same patient transactionally).
- ``PAUSE`` / ``RESUME``— clinician plan lifecycle actions.
- ``ARCHIVE``           — superseded by a newer approval, or retired.

Pure — no DB/FastAPI imports.
"""

from app.models.enums import CarePlanStatus

PlanEvent = str

_ALLOWED: dict[str, dict[CarePlanStatus, CarePlanStatus]] = {
    "GENERATE_DRAFT": {
        CarePlanStatus.DRAFT: CarePlanStatus.PENDING_REVIEW,
        CarePlanStatus.PENDING_REVIEW: CarePlanStatus.PENDING_REVIEW,
        CarePlanStatus.CHANGES_REQUESTED: CarePlanStatus.PENDING_REVIEW,
    },
    "SUBMIT_CHANGES": {
        CarePlanStatus.PENDING_REVIEW: CarePlanStatus.CHANGES_REQUESTED,
        CarePlanStatus.CHANGES_REQUESTED: CarePlanStatus.CHANGES_REQUESTED,
    },
    "REVISION_APPLIED": {
        CarePlanStatus.DRAFT: CarePlanStatus.PENDING_REVIEW,
        CarePlanStatus.PENDING_REVIEW: CarePlanStatus.PENDING_REVIEW,
        CarePlanStatus.CHANGES_REQUESTED: CarePlanStatus.PENDING_REVIEW,
    },
    "SAVE_ITEMS": {
        CarePlanStatus.DRAFT: CarePlanStatus.PENDING_REVIEW,
        CarePlanStatus.PENDING_REVIEW: CarePlanStatus.PENDING_REVIEW,
        CarePlanStatus.CHANGES_REQUESTED: CarePlanStatus.PENDING_REVIEW,
    },
    "APPROVE": {
        CarePlanStatus.PENDING_REVIEW: CarePlanStatus.APPROVED,
        # Approving straight out of CHANGES_REQUESTED is allowed so a failed
        # revision job can never wedge a plan the clinician is happy with.
        CarePlanStatus.CHANGES_REQUESTED: CarePlanStatus.APPROVED,
    },
    "PAUSE": {
        CarePlanStatus.APPROVED: CarePlanStatus.PAUSED,
    },
    "RESUME": {
        CarePlanStatus.PAUSED: CarePlanStatus.APPROVED,
    },
    "ARCHIVE": {
        status: CarePlanStatus.ARCHIVED
        for status in CarePlanStatus
        if status is not CarePlanStatus.ARCHIVED
    },
}


class InvalidPlanTransitionError(Exception):
    """Raised when an event is not legal for the plan's current status."""

    def __init__(self, current: CarePlanStatus, event: str) -> None:
        self.current = current
        self.event = event
        super().__init__(f"illegal plan transition: {current.value} + {event}")


def can_transition(current: CarePlanStatus, event: str) -> bool:
    """Whether `event` may fire from `current` (no exception)."""
    return current in _ALLOWED.get(event, {})


def transition(current: CarePlanStatus, event: str) -> CarePlanStatus:
    """The status resulting from `event` firing on `current`.

    Raises InvalidPlanTransitionError when the transition is illegal — the
    API layer maps that to 409; AI jobs use `can_transition` to skip
    transitions made moot by a concurrent clinician action.
    """
    table = _ALLOWED.get(event)
    if table is None or current not in table:
        raise InvalidPlanTransitionError(current, event)
    return table[current]


def is_live(status: CarePlanStatus) -> bool:
    """A live plan still owns its patient's "current program" slot; only one
    live plan may exist per patient at a time."""
    return status is not CarePlanStatus.ARCHIVED
