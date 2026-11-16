"""Pydantic v2 models for AI module payloads (plan §4).

These models are the contract on every server boundary the AI module touches:
real gateway output, job result payloads, AND the mock-mode fixtures — the
same models validate all three so fixtures can never drift from the contract.
LLM output is untrusted input; every payload is parsed against these models
before use.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.plan.items import PlanDosage, PlanItemData

FieldSource = Literal["ai", "manual"]


class TranscriptSegment(BaseModel):
    start: float = Field(ge=0)
    end: float = Field(ge=0)
    text: str = Field(min_length=1)
    speaker: str | None = None


class SttResult(BaseModel):
    """Output of the STT job: audio → transcript text + segments."""

    text: str = Field(min_length=1)
    segments: list[TranscriptSegment]
    duration_seconds: float | None = Field(default=None, ge=0)


class SoapField(BaseModel):
    """One SOAP field with its provenance: content, source, confidence and
    the `needsManualInput` fallback for schema failures / low confidence.
    Parsed from snake_case gateway JSON; stored on the assessment JSONB in
    the codebase's camelCase convention via `model_dump(by_alias=True)`."""

    model_config = ConfigDict(populate_by_name=True)

    content: str
    source: FieldSource = "ai"
    confidence: float = Field(ge=0, le=1)
    needs_manual_input: bool = Field(
        default=False, serialization_alias="needsManualInput"
    )


class RestrictionItem(BaseModel):
    kind: str = Field(min_length=1, max_length=100)
    detail: str | None = None


class SoapExtraction(BaseModel):
    """Output of the extraction job: transcript → structured SOAP."""

    subjective: SoapField
    objective: SoapField
    assessment: SoapField
    plan: SoapField
    restrictions: list[RestrictionItem]
    # Gaps that drive the clarification UI (spec flow step 4).
    missing_fields: list[str]
    # Suggested taxonomy (by name — the clinician's SOAP editor selects the
    # actual pathway/stage refs; the extraction never writes them).
    pathway_name: str | None = None
    stage_name: str | None = None


# The dosage shape is the canonical service model; the AI contract reuses it.
ExerciseDosage = PlanDosage


class PlanItemProposal(PlanItemData):
    """One proposed plan item: the canonical item plus the AI-contract
    protocol references. Exercise IDs are post-validated server-side against
    the catalogue (must exist and be PUBLISHED) — see plan §4."""

    protocol_references: list[str]


class PlanDraft(BaseModel):
    """Output of the draft generation job."""

    items: list[PlanItemProposal]

    @field_validator("items")
    @classmethod
    def _non_empty(cls, value: list[PlanItemProposal]) -> list[PlanItemProposal]:
        if not value:
            raise ValueError("a plan draft must propose at least one item")
        return value


class PlanRevision(BaseModel):
    """Output of the revision job: the revised items (the structured diff vs
    the previous snapshot is computed server-side by `app/services/plan/diff`
    and stored on the PlanRevision row — never by the LLM)."""

    items: list[PlanItemProposal]

    @field_validator("items")
    @classmethod
    def _non_empty(cls, value: list[PlanItemProposal]) -> list[PlanItemProposal]:
        if not value:
            raise ValueError("a plan revision must contain at least one item")
        return value
