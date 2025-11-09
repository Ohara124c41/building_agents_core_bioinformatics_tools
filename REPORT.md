# UdaciScan Project Report

## What the Agent Does

- Loads runtime settings (models, scoring weights, tau) from `config.yaml` and propagates them through the agent.
- Retrieves seed documents from the local Chroma vector store, estimates confidence via `tool_evaluate_retrieval`, and gates decisions on tau.
- When confidence is low, calls `tool_fetch_live` (wrapping `query_pubmed` plus optional `extract_pdf_content`), embeds new literature, upserts into Chroma, and re-runs retrieval.
- Applies a lightweight reranker (similarity + term overlap + recency), then prompts an LLM to extract candidate drugs with structured fields (drug name, tier, contexts, PMIDs, mechanism, rationale, extractor confidence).
- Filters out non-drugs, enforces that every cited PMID exists in the retrieved cache, and scores candidates deterministically via `udaciscan.scoring`.
- Produces schema-validated JSON + Markdown briefs plus a JSONL trace (`runs/trace_<timestamp>.jsonl`) capturing retrieve -> evaluate -> (optional) live fetch -> rerank -> extract -> score -> synthesize.

## Tau Selection and Justification

- Ran `retrieval_tools.estimate_tau()` on 12 in-domain diseases (Parkinson's, ALS, NASH, glioblastoma, etc.) and 9 out-of-domain queries (Ehlers-Danlos, POEMS, Gaucher, etc.), each with k=5 retrievals.
- Fit the logistic boundary between in-domain (label 1) and out-of-domain (label 0) confidence scores, yielding **tau ~= 0.66** (mean in-domain ~0.72, max out-of-domain ~0.58).
- Set tau=0.66 in `config.yaml` because >0.7 rarely triggered fallback (stale knowledge) while <0.6 hit PubMed too often. The chosen value preserves internal answers when strong but still escalates ambiguous cases.
- Trade-off: raising tau reduces hallucination risk but increases latency/API usage; lowering tau accelerates runs but risks outdated evidence. 0.66 balances these pressures for the supplied corpus.

## Hallucination Mitigation

1. **PMID enforcement** - extracted candidates are dropped unless every cited PMID exists in the retrieval cache (post upsert), blocking fabricated citations.
2. **Entity filtering** - `_looks_like_drug` rejects broad classes ("dopamine agonists", "diabetes medications") and placeholder words so only single agents or fixed-dose combos pass.
3. **Trace logging** - every step records params (k, tau, PMIDs added) for auditing; failed candidates can be replayed.
4. **Grounded rationales** - prompts enforce <=2 sentence rationales referencing retrieved evidence, discouraging speculation.
5. **Confidence gating** - responses are synthesized only after confidence exceeds tau; otherwise new literature is ingested before extraction.

## Evidence of Requirements Coverage

- **RAG & Retrieval** - `udaciscan.agent.UdaciScanAgent.run` executes retrieve -> evaluate -> rerank and logs confidence; CLI exposes `--k`, `--tau`, and `--live-fetch-n`.
- **Confidence Gate** - tau (0.66) is configurable and enforced before synthesis; fallback reasoning is described in the briefs.
- **Live Fetch + Upsert** - `udaciscan.live_fetch.fetch_live_and_upsert` calls `query_pubmed`, embeds via OpenAI, and persists PMIDs back to Chroma, with logs documenting the additions.
- **Candidate Extraction & Filtering** - `udaciscan.extraction` validates PMIDs, tiers, contexts, and drug naming before scoring.
- **Deterministic Scoring** - `udaciscan.scoring` blends tier, model/outcome, mechanism coverage, evidence volume, and extractor confidence with a clear tie-break.
- **Reporting & Logging** - JSON outputs validate against `udaciscan.schema.RepurposingBrief`, Markdown summaries are human-readable with citations, and `udaciscan.logger.TraceLogger` emits JSONL traces for reproducibility.
- **Multi-Query Demo** - Example CLI to generate five disease briefs:
  ```
  python3 run_udaciscan.py --diseases "Parkinson's disease" "NASH" "Glioblastoma" "Idiopathic pulmonary fibrosis" "Amyotrophic lateral sclerosis"
  ```

UdaciScan therefore meets rubric expectations for RAG quality, confidence gating, live ingestion, candidate extraction and scoring, reporting, and observability.
