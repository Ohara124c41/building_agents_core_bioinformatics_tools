"""Pydantic schema for UdaciScan outputs."""
from __future__ import annotations

from datetime import datetime
from typing import List

from pydantic import BaseModel, Field, field_validator

from .types import EvidenceModel, EvidenceOutcome, EvidenceTier


class CandidateContextModel(BaseModel):
    model: EvidenceModel
    outcome: EvidenceOutcome


class CandidateModel(BaseModel):
    rank: int = Field(ge=1)
    drug_name: str
    normalized_name: str
    mechanism: str
    evidence_tier: EvidenceTier
    rationale: str = Field(min_length=1, max_length=480)
    score: float = Field(ge=0.0, le=1.2)
    pmids: List[str] = Field(min_length=1)
    mechanism_terms: List[str] = Field(default_factory=list)
    contexts: List[CandidateContextModel] = Field(default_factory=list)
    extractor_confidence: float = Field(ge=0.0, le=1.0)

    @field_validator("pmids", mode="before")
    @classmethod
    def _strip_pmids(cls, value: List[str]) -> List[str]:
        return [str(p).strip() for p in value if str(p).strip()]


class RepurposingBrief(BaseModel):
    disease: str
    generated_at: datetime
    method_summary: str
    confidence: float = Field(ge=0.0, le=1.0)
    limitations: List[str]
    candidates: List[CandidateModel]
