"""Shared contracts. Model text and validator-generated text stay separate."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

LANGUAGES = ("English", "Hindi", "Hinglish")
MAX_COUNT = 2**53 - 1  # Streamlit sends numbers through JavaScript.
Count = Annotated[int, Field(ge=0, le=MAX_COUNT)]
EvidenceID = Annotated[str, StringConstraints(pattern=r"^E[1-9][0-9]{0,2}$")]
ClaimID = Annotated[str, StringConstraints(pattern=r"^C[1-9][0-9]{0,2}$")]
ShortText = Annotated[str, StringConstraints(pattern=r"\S", max_length=300)]
Status = Literal["supported", "held", "invalid"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class EvidenceRecord(Contract):
    id: EvidenceID
    kind: Literal["code", "description", "test_report"]
    text: str = Field(min_length=1, max_length=8000)
    public_allowed: bool = False
    synthetic: bool = False
    test_passed: Count | None = None
    test_total: Count | None = None


class EvidenceReference(Contract):
    id: EvidenceID
    quote: str = Field(pattern=r"\S", max_length=500)


class CandidateClaim(Contract):
    claim_id: ClaimID
    skill_key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")
    description: ShortText
    evidence: list[EvidenceReference] = Field(min_length=1, max_length=3)
    reported_passed: Count | None = None
    reported_total: Count | None = None


class NextTask(Contract):
    title: str = Field(pattern=r"\S", max_length=150)
    instructions: str = Field(pattern=r"\S", max_length=1200)
    example: str = Field(pattern=r"\S", max_length=500)
    success_criteria: list[ShortText] = Field(min_length=1, max_length=5)


class Analysis(Contract):
    claims: list[CandidateClaim] = Field(max_length=5)
    gaps: list[ShortText] = Field(max_length=4)
    next_task: NextTask


class ValidationResult(Contract):
    claim_id: ClaimID
    status: Status
    reasons: list[str]
    evidence_summaries: list[str]
    safe_text: str
    synthetic: bool = False
