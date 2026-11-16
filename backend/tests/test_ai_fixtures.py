"""AI config + fixture unit tests (plan §9 task 6 done-when:
`is_mock_mode()` and the mock-mode fixtures resolve)."""

import pytest

from app.ai.config import is_mock_mode
from app.ai.fixtures import (
    FIXTURE_NAMES,
    load_fixture,
    mock_plan_draft,
    mock_plan_revision,
    mock_soap_extraction,
    mock_stt_result,
)
from app.ai.schemas import PlanDraft, PlanRevision, SoapExtraction, SttResult
from app.core.config import Settings


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("HY_LLM_API_KEY", "HY_LLM_FORCE_MOCK"):
        monkeypatch.delenv(var, raising=False)


def test_mock_mode_when_key_absent(clean_env: None) -> None:
    assert is_mock_mode(Settings(_env_file=None)) is True


def test_mock_mode_when_force_mock_even_with_key(clean_env: None) -> None:
    settings = Settings(_env_file=None, hy_llm_api_key="a-key", hy_llm_force_mock=True)
    assert is_mock_mode(settings) is True


def test_no_mock_mode_when_key_present(clean_env: None) -> None:
    settings = Settings(_env_file=None, hy_llm_api_key="a-key", hy_llm_force_mock=False)
    assert is_mock_mode(settings) is False


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_every_fixture_resolves_against_its_contract(name: str) -> None:
    model = load_fixture(name)
    assert model is not None


def test_stt_fixture_resolves() -> None:
    result = mock_stt_result()
    assert isinstance(result, SttResult)
    assert result.text
    assert result.segments
    assert all(segment.end >= segment.start for segment in result.segments)


def test_soap_extraction_fixture_resolves() -> None:
    extraction = mock_soap_extraction()
    assert isinstance(extraction, SoapExtraction)
    # The low-confidence objective field must be flagged for manual entry.
    assert extraction.objective.needs_manual_input is True
    assert extraction.missing_fields


def test_plan_draft_fixture_resolves() -> None:
    draft = mock_plan_draft()
    assert isinstance(draft, PlanDraft)
    assert draft.items
    assert all(item.schedule_days for item in draft.items)


def test_plan_revision_fixture_resolves() -> None:
    revision = mock_plan_revision()
    assert isinstance(revision, PlanRevision)
    assert revision.items


def test_unknown_fixture_name_is_rejected() -> None:
    with pytest.raises(KeyError):
        load_fixture("does_not_exist")
