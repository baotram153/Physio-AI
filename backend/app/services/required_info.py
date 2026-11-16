"""Required-information gate (plan §4, spec flow step 4).

Before draft generation is enabled the system checks (a) required assessment
fields (pathway, stage, restrictions, S/A/P essentials — the objective field
may legitimately be pending goniometry) and (b) required patient profile
fields. The required-field lists live HERE, in one backend constant, so the
generation gate, the clarification banner, and the onboarding `missingFields`
agree. Missing essentials → generation blocked until the clinician resolves
them (fill manually, or mark the field explicitly-not-available).

Explicitly-not-available conventions:
- SOAP fields: `{"notAvailable": true}` with empty content.
- Restrictions: the well-known `{"kind": "none"}` marker — a patient may
  legitimately have no restrictions (the extraction prompt emits it when
  nothing is reported; the clinician can set it manually).

Pure — no DB/FastAPI imports. Field tokens: `patient.<step>` (onboarding step
names), `assessment.pathway` / `assessment.stage` / `assessment.restrictions`
/ `soap.subjective|assessment|plan`.
"""

from collections.abc import Mapping, Sequence


class RequiredInfoMissingError(Exception):
    """Raised by `ensure_required_info` when the gate blocks generation."""

    def __init__(self, missing: list[str]) -> None:
        self.missing = missing
        super().__init__("required info missing: " + ", ".join(missing))


# SOAP essentials (S/A/P). A field is resolved when it has content or is
# explicitly marked not-available ({"notAvailable": true}).
REQUIRED_SOAP_FIELDS: tuple[str, ...] = ("subjective", "assessment", "plan")

_ASSESSMENT_FIELD_LABELS: tuple[tuple[str, str], ...] = (
    ("pathway", "assessment.pathway"),
    ("stage", "assessment.stage"),
    ("restrictions", "assessment.restrictions"),
)


def soap_field_is_resolved(field: object) -> bool:
    """A SOAP field is resolved when it has non-empty content or carries the
    explicit not-available marker the clarification flow sets."""
    if not isinstance(field, Mapping):
        return False
    if field.get("notAvailable") is True:
        return True
    content = field.get("content")
    return isinstance(content, str) and content.strip() != ""


def missing_required_info(
    *,
    patient_missing_fields: Sequence[str],
    has_verified_assessment: bool,
    pathway_id: object,
    stage_id: object,
    restrictions: Sequence[object],
    soap: Mapping[str, object],
) -> list[str]:
    """The gate: everything that must be resolved before generation runs.

    `patient_missing_fields` is the Patient.missing_fields list maintained by
    the onboarding service — the single shared source, so the gate can never
    disagree with the clarification banner.
    """
    missing: list[str] = [f"patient.{step}" for step in patient_missing_fields]

    if not has_verified_assessment:
        missing.append("assessment.verified")
        # A missing assessment makes its own fields moot — report them all
        # so the clarification banner is complete in one pass.
        missing.extend(label for _, label in _ASSESSMENT_FIELD_LABELS)
        missing.extend(f"soap.{name}" for name in REQUIRED_SOAP_FIELDS)
        return missing

    for present, label in (
        (pathway_id, "assessment.pathway"),
        (stage_id, "assessment.stage"),
        (restrictions, "assessment.restrictions"),
    ):
        if present is None or (isinstance(present, (list, tuple)) and len(present) == 0):
            missing.append(label)
    missing.extend(
        f"soap.{name}"
        for name in REQUIRED_SOAP_FIELDS
        if not soap_field_is_resolved(soap.get(name))
    )
    return missing


def ensure_required_info(
    *,
    patient_missing_fields: Sequence[str],
    has_verified_assessment: bool,
    pathway_id: object,
    stage_id: object,
    restrictions: Sequence[object],
    soap: Mapping[str, object],
) -> None:
    """Raise RequiredInfoMissingError unless the gate passes."""
    missing = missing_required_info(
        patient_missing_fields=patient_missing_fields,
        has_verified_assessment=has_verified_assessment,
        pathway_id=pathway_id,
        stage_id=stage_id,
        restrictions=restrictions,
        soap=soap,
    )
    if missing:
        raise RequiredInfoMissingError(missing)
