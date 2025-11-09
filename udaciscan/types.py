"""Typed helpers used throughout UdaciScan."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional, TypedDict


class RetrievedDoc(TypedDict, total=False):
    id: str
    text: str
    metadata: Dict[str, object]
    distance: float
    rerank_score: float


EvidenceTier = Literal["preclinical", "phase-1", "phase-2", "phase-3"]
EvidenceModel = Literal["human", "animal", "in_vitro"]
EvidenceOutcome = Literal["benefit", "mixed", "no_effect", "harm"]


@dataclass
class CandidateContext:
    model: EvidenceModel
    outcome: EvidenceOutcome


@dataclass
class ExtractedCandidate:
    drug_name: str
    normalized_name: str
    mechanism: str
    mechanism_terms: List[str] = field(default_factory=list)
    evidence_tier: EvidenceTier = "preclinical"
    pmids: List[str] = field(default_factory=list)
    contexts: List[CandidateContext] = field(default_factory=list)
    rationale: str = ""
    extractor_confidence: float = 0.0

    def unique_pmids(self) -> List[str]:
        seen = []
        for pmid in self.pmids:
            if pmid not in seen:
                seen.append(pmid)
        return seen
