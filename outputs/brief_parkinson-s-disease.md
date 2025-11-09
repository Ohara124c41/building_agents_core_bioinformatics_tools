# UdaciScan Repurposing Brief - Parkinson's disease

**Generated:** 2025-11-09T21:25:29.827322 UTC
**Confidence:** 0.68

## Candidates

_No actionable candidates surfaced._
## Methods & Limitations

Seed retrieval from Chroma (k=12) yielded a confidence of 0.68 with tau=0.66. Confidence fell below tau so UdaciScan fetched live PubMed articles, upserted them into Chroma, and re-ran retrieval before extraction.

- Only abstracts and accessible PDFs are ingested; paywalled full texts may be missing.
- LLM-based extraction is validated against retrieved PMIDs but may miss subtle signals.
- Information is for research use only and is not medical advice.
