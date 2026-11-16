"""Mock-mode fixtures (plan §4).

When `is_mock_mode()` is true, every AI path (STT, extraction, draft,
revision) resolves from these canned fixtures so the entire flow is demoable
before the gateway key exists — degraded results, never errors.

Each JSON file is loaded and runtime-validated by the same Pydantic model as
real gateway output (`app.ai.schemas`), so the fixtures cannot drift from the
contract. Note: the UUIDs inside the plan fixtures are placeholders — the
mock job handlers reconcile them against PUBLISHED catalogue exercises before
any draft is persisted.
"""

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.ai.schemas import PlanDraft, PlanRevision, SoapExtraction, SttResult

_FIXTURES_DIR = Path(__file__).parent

FIXTURE_NAMES = ("stt", "soap_extraction", "plan_draft", "plan_revision")

_MODELS: dict[str, type[BaseModel]] = {
    "stt": SttResult,
    "soap_extraction": SoapExtraction,
    "plan_draft": PlanDraft,
    "plan_revision": PlanRevision,
}


def _fixture_data(name: str) -> dict[str, Any]:
    if name not in _MODELS:
        raise KeyError(f"unknown fixture {name!r} (expected one of {FIXTURE_NAMES})")
    path = _FIXTURES_DIR / f"{name}.json"
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def load_fixture(name: str) -> BaseModel:
    """Load one fixture, validated against its Pydantic contract."""
    return _MODELS[name].model_validate(_fixture_data(name))


def mock_stt_result() -> SttResult:
    return SttResult.model_validate(_fixture_data("stt"))


def mock_soap_extraction() -> SoapExtraction:
    return SoapExtraction.model_validate(_fixture_data("soap_extraction"))


def mock_plan_draft() -> PlanDraft:
    return PlanDraft.model_validate(_fixture_data("plan_draft"))


def mock_plan_revision() -> PlanRevision:
    return PlanRevision.model_validate(_fixture_data("plan_revision"))
