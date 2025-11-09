"""UdaciScan agent orchestration."""
from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Sequence

from config import load_settings
from retrieval_tools import evaluate_retrieval, retrieve_internal
from .extraction import extract_candidates
from .live_fetch import fetch_live_and_upsert
from .logger import TraceLogger
from .rerank import rerank_documents
from .reporting import save_outputs
from .schema import CandidateContextModel, CandidateModel, RepurposingBrief
from .scoring import rank_candidates
from .types import RetrievedDoc
from .utils import clamp, progress_spinner


def _cli_log(message: str) -> None:
    print(f"[UdaciScan] {message}", flush=True)


def tool_retrieve_internal(query: str, k: int) -> List[RetrievedDoc]:
    return retrieve_internal(query, k=k)


def tool_evaluate_retrieval(query: str, docs: Sequence[RetrievedDoc]) -> float:
    return evaluate_retrieval(query, list(docs))


def tool_fetch_live(query: str, n: int) -> tuple[int, List[str]]:
    return fetch_live_and_upsert(query, n)


class UdaciScanAgent:
    def __init__(self, settings=None):
        self.settings = settings or load_settings()

    def run(
        self,
        disease: str,
        *,
        output_dir: str = "outputs",
        trace_dir: str = "runs",
    ) -> Dict[str, str]:
        logger = TraceLogger(disease, trace_dir=trace_dir)
        query = disease
        with progress_spinner(f"Retrieving internal documents for '{disease}' (k={self.settings.k})"):
            docs = tool_retrieve_internal(query, self.settings.k)
        logger.log("retrieve", count=len(docs), k=self.settings.k)

        confidence = tool_evaluate_retrieval(query, docs)
        _cli_log(f"Confidence estimate: {confidence:.2f} (tau={self.settings.tau:.2f})")
        logger.log("evaluate", confidence=confidence, tau=self.settings.tau)

        attempts = 0
        fallback_triggered = False
        while confidence < self.settings.tau and attempts < self.settings.max_attempts:
            fallback_triggered = True
            _cli_log("Confidence below tau - fetching live PubMed literature...")
            with progress_spinner("Fetching live PubMed records and upserting"):
                added, pmids = fetch_live_and_upsert(query, self.settings.live_fetch_n)
            logger.log(
                "live_fetch",
                added=added,
                fetched_pmids=pmids[:10],
            )
            _cli_log(f"Upserted {added} new documents; re-querying Chroma...")
            attempts += 1
            with progress_spinner("Re-querying internal store after upsert"):
                docs = tool_retrieve_internal(query, self.settings.k)
            confidence = tool_evaluate_retrieval(query, docs)
            _cli_log(f"New confidence: {confidence:.2f}")
            logger.log(
                "requery",
                attempt=attempts,
                confidence=confidence,
                count=len(docs),
            )

        _cli_log("Reranking retrieved documents...")
        reranked = rerank_documents(query, list(docs))
        logger.log("rerank", top=min(5, len(reranked)))

        extraction_docs = reranked[: min(self.settings.k, 8)]
        with progress_spinner("Extracting candidate drugs via LLM"):
            candidates = extract_candidates(disease, extraction_docs)
        logger.log("extract", candidate_count=len(candidates))

        forced_attempts = 0
        while not candidates and forced_attempts < self.settings.max_attempts:
            forced_attempts += 1
            fallback_triggered = True
            _cli_log("No valid candidates extracted; fetching additional live literature...")
            with progress_spinner("Fetching live PubMed records and upserting"):
                added, pmids = fetch_live_and_upsert(query, self.settings.live_fetch_n)
            logger.log(
                "live_fetch_retry",
                added=added,
                fetched_pmids=pmids[:10],
            )
            with progress_spinner("Re-querying internal store after upsert"):
                docs = tool_retrieve_internal(query, self.settings.k)
            confidence = tool_evaluate_retrieval(query, docs)
            logger.log(
                "requery_after_empty",
                attempt=forced_attempts,
                confidence=confidence,
                count=len(docs),
            )
            reranked = rerank_documents(query, list(docs))
            with progress_spinner("Extracting candidate drugs via LLM"):
                candidates = extract_candidates(disease, reranked[: min(self.settings.k, 8)])
            logger.log("extract_retry", candidate_count=len(candidates), attempt=forced_attempts)

        scored = rank_candidates(candidates)
        _cli_log(f"Scored {len(scored)} candidates; synthesizing brief...")
        models: List[CandidateModel] = []
        for idx, (cand, score) in enumerate(scored, start=1):
            contexts = [
                CandidateContextModel(model=c.model, outcome=c.outcome)
                for c in cand.contexts
            ]
            models.append(
                CandidateModel(
                    rank=idx,
                    drug_name=cand.drug_name,
                    normalized_name=cand.normalized_name,
                    mechanism=cand.mechanism,
                    evidence_tier=cand.evidence_tier,
                    rationale=cand.rationale[:460],
                    score=round(score, 4),
                    pmids=cand.unique_pmids(),
                    mechanism_terms=cand.mechanism_terms,
                    contexts=contexts,
                    extractor_confidence=cand.extractor_confidence,
                )
            )

        method_summary = (
            f"Seed retrieval from Chroma (k={self.settings.k}) yielded a confidence of "
            f"{confidence:.2f} with tau={self.settings.tau:.2f}. "
        )
        if fallback_triggered:
            method_summary += (
                "Confidence fell below tau so UdaciScan fetched live PubMed articles, "
                "upserted them into Chroma, and re-ran retrieval before extraction."
            )
        else:
            method_summary += "Confidence exceeded tau, so the response relied on internal knowledge."

        limitations = [
            "Only abstracts and accessible PDFs are ingested; paywalled full texts may be missing.",
            "LLM-based extraction is validated against retrieved PMIDs but may miss subtle signals.",
            "Information is for research use only and is not medical advice.",
        ]

        brief = RepurposingBrief(
            disease=disease,
            generated_at=datetime.utcnow(),
            method_summary=method_summary,
            confidence=clamp(confidence),
            limitations=limitations,
            candidates=models,
        )
        json_path, md_path = save_outputs(brief, output_dir=output_dir)
        _cli_log(f"Outputs saved to {json_path} and {md_path}")
        logger.log(
            "synthesize",
            candidates=len(models),
            json=str(json_path),
            markdown=str(md_path),
        )
        logger.flush()
        return {"json": str(json_path), "markdown": str(md_path), "trace": str(logger.path)}
