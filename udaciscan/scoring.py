"""Deterministic scoring for candidate drugs."""
from __future__ import annotations

from typing import List, Tuple

from config import load_settings
from .types import CandidateContext, ExtractedCandidate

settings = load_settings()
SCORING = settings.scoring


def _tier_weight(tier: str) -> float:
    return float(SCORING["evidence_weights"].get(tier, 0.0))


def _context_quality(contexts: List[CandidateContext]) -> float:
    if not contexts:
        return 0.0
    weights = []
    for ctx in contexts:
        model_w = float(SCORING["model_weights"].get(ctx.model, 0.0))
        outcome_w = float(SCORING["outcome_weights"].get(ctx.outcome, 0.0))
        weights.append(model_w * outcome_w)
    return sum(weights) / len(weights)


def _mechanism_score(mech_terms: List[str]) -> float:
    if not mech_terms:
        return 0.0
    # Saturate at 1.0 once we have >=3 concrete mechanism terms.
    return min(1.0, len(mech_terms) / 3.0)


def _volume_score(pmids: List[str]) -> float:
    unique = len({p for p in pmids if p})
    if unique == 0:
        return 0.0
    # Log-like scaling with gentle saturation.
    return min(1.0, unique / 4.0)


def score_candidate(cand: ExtractedCandidate) -> float:
    weights = SCORING["weights"]
    tier_component = _tier_weight(cand.evidence_tier)
    quality_component = _context_quality(cand.contexts)
    mech_component = _mechanism_score(cand.mechanism_terms)
    volume_component = _volume_score(cand.pmids)
    confidence_component = cand.extractor_confidence

    score = (
        weights["tier"] * tier_component
        + weights["quality"] * quality_component
        + weights["mechanism"] * mech_component
        + weights["volume"] * volume_component
        + weights["confidence"] * confidence_component
    )

    has_human_benefit = any(
        ctx.model == "human" and ctx.outcome == "benefit" for ctx in cand.contexts
    )
    if has_human_benefit and cand.evidence_tier in {"phase-2", "phase-3"}:
        score += SCORING["bonus"].get("human_benefit_phase2plus", 0.0)
    return max(0.0, min(1.2, score))


def rank_candidates(cands: List[ExtractedCandidate]) -> List[Tuple[ExtractedCandidate, float]]:
    scored = [(cand, score_candidate(cand)) for cand in cands]
    scored.sort(
        key=lambda item: (-item[1], item[0].normalized_name.lower(), item[0].drug_name.lower())
    )
    return scored
