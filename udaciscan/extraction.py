"""LLM-driven candidate extraction from retrieved documents."""
from __future__ import annotations

import json
import re
from typing import Dict, List, Sequence, Set

from config import load_settings
from llm_utils import chat_completion, try_extract_json
from .types import CandidateContext, ExtractedCandidate
from .utils import shorten

settings = load_settings()

ALLOWED_TIERS = {"preclinical", "phase-1", "phase-2", "phase-3"}
ALLOWED_MODELS = {"human", "animal", "in_vitro"}
ALLOWED_OUTCOMES = {"benefit", "mixed", "no_effect", "harm"}


def _format_doc(doc: Dict[str, object]) -> str:
    meta = doc.get("metadata") or {}
    pmid = (meta or {}).get("pmid") or ""
    title = (meta or {}).get("title") or ""
    year = (meta or {}).get("year") or ""
    snippet = shorten((doc.get("text") or "").replace("\n", " "), 900)
    return f"PMID:{pmid} ({year}) - {title}\nSnippet: {snippet}"


PROMPT_TEMPLATE = """You are UdaciScan, an evidence-grounded biomedical agent.
From the provided evidence, extract repurposing candidates (single drugs) for the disease "{disease}".

Rules:
- Respond with a JSON array only, no prose.
- Each object must contain: drug_name, normalized_name, pmids (list of strings), evidence_tier, contexts (list of objects {{model, outcome}}),
  mechanism (1 sentence), mechanism_terms (list of pathway/target words), rationale (<=2 sentences grounded in evidence), extractor_confidence (0-1 float).
- Only cite PMIDs that appear in the supplied evidence.
- Reject classes or vague therapies (e.g., "stem cell therapy", "dopamine agonists", "diabetes medications"); keep single agents or fixed-dose combos such as "metformin", "ursodeoxycholic acid", or "lopinavir/ritonavir".
- Never return placeholder words like "acid", "drug", "compound", "medication", or "agent" as the drug_name.
- If no valid single agents are available, return an empty list rather than citing broad classes.
- Evidence tiers must be one of: preclinical, phase-1, phase-2, phase-3.
- Context model ∈ {{human, animal, in_vitro}} and outcome ∈ {{benefit, mixed, no_effect, harm}}.
- Prefer ≤4 candidates ranked by strength of evidence.

Evidence:
{evidence_block}
"""


def _call_extractor(
    disease: str,
    docs: Sequence[Dict[str, object]],
    invalid_names: Sequence[str] | None = None,
) -> List[Dict[str, object]]:
    evidence = "\n\n".join(_format_doc(doc) for doc in docs)
    invalid_block = ""
    if invalid_names:
        bad = ", ".join(sorted(set(name.strip() for name in invalid_names if name.strip())))
        if bad:
            invalid_block = (
                "\n\nInvalid candidates from the previous attempt that MUST be excluded: "
                f"{bad}. Replace them with concrete single-drug names if evidence exists."
            )
    prompt = PROMPT_TEMPLATE.format(disease=disease, evidence_block=evidence) + invalid_block
    response = chat_completion(
        [
            {"role": "system", "content": "You extract structured biomedical evidence without hallucinating."},
            {"role": "user", "content": prompt},
        ],
        response_format=None,
        temperature=0.1,
        max_output_tokens=800,
    )
    parsed = try_extract_json(response)
    if parsed is None:
        raise ValueError("Extractor response was not valid JSON.")
    if isinstance(parsed, dict) and "candidates" in parsed:
        parsed = parsed["candidates"]
    if not isinstance(parsed, list):
        raise ValueError("Extractor did not return a list.")
    return parsed


_CLASS_TERMS = [
    "agonist",
    "agonists",
    "antagonist",
    "antagonists",
    "inhibitor",
    "inhibitors",
    "modulator",
    "modulators",
    "antibody",
    "antibodies",
    "vaccines",
    "supplement",
    "supplements",
    "extract",
    "extracts",
    "therapy",
    "transplant",
    "cell",
    "cells",
    "approach",
    "intervention",
    "platform",
    "medication",
    "medications",
    "drug",
    "drugs",
    "agent",
    "agents",
    "compound",
    "compounds",
]


def _looks_like_drug(name: str) -> bool:
    name = name.strip()
    if not name:
        return False
    lowered = name.lower()
    generic_only = {
        "acid",
        "medication",
        "medications",
        "drug",
        "drugs",
        "compound",
        "compounds",
        "agent",
        "agents",
        "therapy",
        "treatment",
    }
    if lowered in generic_only:
        return False
    for term in _CLASS_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", lowered):
            # Allow fixed-dose combos like "lopinavir/ritonavir" but reject broad classes.
            if "/" in lowered and all(part.strip() for part in lowered.split("/")):
                continue
            return False
    # Reject plain plurals like "statins" or "dopamine agonists"
    if lowered.endswith("s") and " " not in lowered and len(lowered) > 4:
        return False
    return True


def _sanitize_contexts(contexts_raw: List[Dict[str, str]]) -> List[CandidateContext]:
    cleaned: List[CandidateContext] = []
    for ctx in contexts_raw:
        model = (ctx.get("model") or "").replace("-", "_").lower()
        outcome = (ctx.get("outcome") or "").replace("-", "_").lower()
        if model in ALLOWED_MODELS and outcome in ALLOWED_OUTCOMES:
            cleaned.append(CandidateContext(model=model, outcome=outcome))  # type: ignore[arg-type]
    return cleaned


def extract_candidates(
    disease: str,
    docs: Sequence[Dict[str, object]],
) -> List[ExtractedCandidate]:
    allowed_pmids: Set[str] = set()
    for doc in docs:
        meta = doc.get("metadata") or {}
        pmid = str((meta or {}).get("pmid") or "").strip()
        if pmid:
            allowed_pmids.add(pmid)

    candidates: List[ExtractedCandidate] = []
    invalid_names: List[str] = []
    last_rejected: List[str] = []
    attempts = 0
    while attempts < 2 and not candidates:
        raw_items = _call_extractor(disease, docs, invalid_names)
        invalid_names = []
        current_rejected: List[str] = []
        for item in raw_items:
            drug_name = str(item.get("drug_name") or "").strip()
            normalized_name = str(item.get("normalized_name") or drug_name).strip().lower()
            if not drug_name or not _looks_like_drug(drug_name):
                if drug_name:
                    invalid_names.append(drug_name)
                    current_rejected.append(drug_name)
                continue
            tier = str(item.get("evidence_tier") or "").lower()
            if tier not in ALLOWED_TIERS:
                tier = "preclinical"
            pmids = [str(p).strip() for p in item.get("pmids", []) if str(p).strip() in allowed_pmids]
            if not pmids:
                continue
            contexts_raw = item.get("contexts") or []
            contexts = _sanitize_contexts(contexts_raw)
            mechanism = str(item.get("mechanism") or "").strip()
            mechanism_terms = [str(t).strip() for t in item.get("mechanism_terms", []) if str(t).strip()]
            rationale = str(item.get("rationale") or "").strip()
            extractor_conf = float(item.get("extractor_confidence") or 0.5)
            candidates.append(
                ExtractedCandidate(
                    drug_name=drug_name,
                    normalized_name=normalized_name or drug_name.lower(),
                    mechanism=mechanism or "Mechanism not reported",
                    mechanism_terms=mechanism_terms,
                    evidence_tier=tier,  # type: ignore[arg-type]
                    pmids=pmids,
                    contexts=contexts,
                    rationale=rationale or "Evidence referenced in cited PMIDs.",
                    extractor_confidence=max(0.0, min(1.0, extractor_conf)),
                )
            )
        attempts += 1
        if current_rejected:
            last_rejected = current_rejected
    if not candidates and last_rejected:
        print(
            "[UdaciScan] Dropped invalid candidate names:",
            ", ".join(sorted(set(last_rejected))),
            flush=True,
        )
    return candidates
