"""Required-information gate unit tests (plan §9 task 7 done-when: generation
is blocked by the required-info gate)."""

import pytest

from app.services.required_info import (
    RequiredInfoMissingError,
    ensure_required_info,
    missing_required_info,
    soap_field_is_resolved,
)


def _resolved_kwargs() -> dict[str, object]:
    return {
        "patient_missing_fields": [],
        "has_verified_assessment": True,
        "pathway_id": "pathway-1",
        "stage_id": "stage-1",
        "restrictions": [{"kind": "knee_flexion_load"}],
        "soap": {
            "subjective": {"content": "Knee pain on stairs."},
            "objective": {"content": ""},
            "assessment": {"content": "Patellofemoral irritation."},
            "plan": {"content": "Progressive quad strengthening."},
        },
    }


def test_gate_passes_when_everything_is_resolved() -> None:
    # Objective is deliberately empty and unresolved — not a required field.
    assert missing_required_info(**_resolved_kwargs()) == []


def test_gate_blocks_on_missing_soap_content() -> None:
    kwargs = _resolved_kwargs()
    kwargs["soap"] = {
        "subjective": {"content": "Knee pain on stairs."},
        "objective": {"content": ""},
        "assessment": {"content": ""},
        "plan": {"content": "Progressive quad strengthening."},
    }
    assert missing_required_info(**kwargs) == ["soap.assessment"]


def test_gate_blocks_on_empty_soap_content() -> None:
    kwargs = _resolved_kwargs()
    kwargs["soap"] = {  # type: ignore[assignment]
        "subjective": {"content": "   "},
        "assessment": {"content": "x"},
        "plan": {"content": "y"},
    }
    assert missing_required_info(**kwargs) == ["soap.subjective"]


def test_explicitly_not_available_marker_resolves_the_field() -> None:
    kwargs = _resolved_kwargs()
    kwargs["soap"] = {
        "subjective": {"content": "", "notAvailable": True},
        "assessment": {"content": "a"},
        "plan": {"content": "b"},
    }
    assert missing_required_info(**kwargs) == []


def test_gate_blocks_on_missing_pathway_stage_restrictions() -> None:
    kwargs = _resolved_kwargs()
    kwargs["pathway_id"] = None
    kwargs["stage_id"] = None
    kwargs["restrictions"] = []
    assert missing_required_info(**kwargs) == [
        "assessment.pathway",
        "assessment.stage",
        "assessment.restrictions",
    ]


def test_gate_blocks_on_missing_patient_fields() -> None:
    kwargs = _resolved_kwargs()
    kwargs["patient_missing_fields"] = ["goals", "history"]
    assert missing_required_info(**kwargs) == ["patient.goals", "patient.history"]


def test_gate_without_verified_assessment_reports_everything() -> None:
    kwargs = _resolved_kwargs()
    kwargs["has_verified_assessment"] = False
    kwargs["pathway_id"] = "ignored"
    missing = missing_required_info(**kwargs)
    assert "assessment.verified" in missing
    assert "soap.subjective" in missing
    assert "assessment.pathway" in missing


def test_soap_field_resolution_rules() -> None:
    assert soap_field_is_resolved({"content": "text"}) is True
    assert soap_field_is_resolved({"content": "  "}) is False
    assert soap_field_is_resolved({"content": ""}) is False
    assert soap_field_is_resolved({"content": "", "notAvailable": True}) is True
    assert soap_field_is_resolved(None) is False
    assert soap_field_is_resolved("text") is False


def test_no_restrictions_marker_resolves_the_gate() -> None:
    """A patient may legitimately have no restrictions: the well-known
    {"kind": "none"} marker is the explicit resolution (plan §4)."""
    kwargs = _resolved_kwargs()
    kwargs["restrictions"] = [{"kind": "none"}]
    assert missing_required_info(**kwargs) == []


def test_ensure_required_info_raises_with_missing_list() -> None:
    kwargs = _resolved_kwargs()
    kwargs["pathway_id"] = None
    with pytest.raises(RequiredInfoMissingError) as excinfo:
        ensure_required_info(**kwargs)
    assert excinfo.value.missing == ["assessment.pathway"]


def test_ensure_required_info_passes_when_resolved() -> None:
    ensure_required_info(**_resolved_kwargs())
