"""Pure patient-onboarding domain logic (plan §6.2 wizard, §9 task 5).

The wizard is step-wise and resumable: every step save persists immediately,
and `onboarding_state.saved_steps` distinguishes "skipped (saved empty)"
from "never visited" so the wizard resumes mid-way after logout/login.

Skipped-or-empty required steps populate the patient's `missing_fields`
(plan §3 Patient), which the clinician sees on the patient record as
clarification requests.

Snapshot shapes are the canonical patient-profile JSONB shapes (seed,
§6.2): profile / history / practical_limitations / goals /
previous_exercise_history. All functions are pure — no DB/FastAPI imports.
"""

from collections.abc import Iterable, Mapping
from typing import TypedDict

from app.models.enums import OnboardingStatus

# Wizard steps in order (plan §6.2). "intro" and "policy" carry no profile
# data: the intro is informational and policy acceptance is recorded as a
# ConsentRecord via the /consent endpoint.
INTRO_STEP = "intro"
POLICY_STEP = "policy"
DATA_STEPS: tuple[str, ...] = ("profile", "history", "goals", "experience")
WIZARD_STEPS: tuple[str, ...] = (INTRO_STEP, POLICY_STEP, *DATA_STEPS)


class PatientSnapshot(TypedDict):
    profile: Mapping[str, object]
    history: Mapping[str, object]
    goals: Mapping[str, object]
    practical_limitations: Mapping[str, object]
    previous_exercise_history: Mapping[str, object]


def _text(mapping: Mapping[str, object], key: str) -> object:
    return mapping.get(key, "")


def _items(mapping: Mapping[str, object], key: str) -> object:
    return mapping.get(key, [])


def _structured(history: Mapping[str, object]) -> Mapping[str, object]:
    value = history.get("structured", {})
    return value if isinstance(value, Mapping) else {}


def _has_text(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _has_items(value: object) -> bool:
    return isinstance(value, list) and any(
        isinstance(item, str) and item.strip() != "" for item in value
    )


def step_is_empty(step: str, snapshot: PatientSnapshot) -> bool:
    """Whether a saved step carries no usable information (was skipped)."""
    if step == "profile":
        return not _has_text(_text(snapshot["profile"], "preferred_name"))
    if step == "history":
        structured = _structured(snapshot["history"])
        limitations = snapshot["practical_limitations"]
        return not (
            _has_items(_items(structured, "conditions"))
            or _has_items(_items(structured, "surgeries"))
            or _has_items(_items(structured, "medications"))
            or _has_text(_text(snapshot["history"], "free_text"))
            or _has_items(_items(limitations, "items"))
            or _has_text(_text(limitations, "free_text"))
        )
    if step == "goals":
        return not (
            _has_items(_items(snapshot["goals"], "chips"))
            or _has_text(_text(snapshot["goals"], "free_text"))
        )
    if step == "experience":
        experience = snapshot["previous_exercise_history"]
        return not (
            _has_items(_items(experience, "experiences"))
            or _has_text(_text(experience, "free_text"))
        )
    raise ValueError(f"Unknown onboarding step: {step}")


def compute_missing_fields(
    *, saved_steps: Iterable[str], snapshot: PatientSnapshot
) -> list[str]:
    """Required steps that are unsaved or saved empty, in wizard order.

    These land on `Patient.missing_fields` and drive the clinician's
    clarification-request list; `policy` is deliberately excluded — consent
    is a hard gate for completing onboarding, not a clarification item.
    """
    saved = set(saved_steps)
    return [
        step
        for step in DATA_STEPS
        if step not in saved or step_is_empty(step, snapshot)
    ]


def compute_onboarding_status(
    *,
    missing_fields: list[str],
    consent_accepted: bool,
) -> OnboardingStatus:
    if not missing_fields and consent_accepted:
        return OnboardingStatus.COMPLETED
    return OnboardingStatus.IN_PROGRESS


def wizard_finished(saved_steps: Iterable[str], consent_accepted: bool) -> bool:
    """Whether the patient has been through every wizard step (consent given
    and each data step saved, possibly empty). This — not the absence of
    missing fields — is what lets a patient into the app: skipped fields stay
    on `missing_fields` as clarification requests (plan §5, §6.2) instead of
    locking the patient in the wizard."""
    return consent_accepted and set(DATA_STEPS) <= set(saved_steps)


def next_unsaved_step(saved_steps: Iterable[str], consent_accepted: bool) -> str:
    """Where the wizard resumes: the first step without progress.

    The intro step counts as done once any later step exists; the policy
    step counts as done when a ConsentRecord exists.
    """
    saved = set(saved_steps)
    if not saved and not consent_accepted:
        return INTRO_STEP
    if not consent_accepted:
        return POLICY_STEP
    for step in DATA_STEPS:
        if step not in saved:
            return step
    # All data steps saved (possibly empty) + consent — nothing left.
    return WIZARD_STEPS[-1]


def merge_step(existing: Mapping[str, object], incoming: Mapping[str, object]) -> dict[str, object]:
    """Additive merge for re-saving a step: nested dicts merge recursively,
    scalar/list values are replaced (plan §3: updates are additive — later
    edits never destroy unrelated keys)."""
    merged = dict(existing)
    for key, value in incoming.items():
        current = merged.get(key)
        if isinstance(current, Mapping) and isinstance(value, Mapping):
            merged[key] = merge_step(current, dict(value))
        else:
            merged[key] = value
    return merged
