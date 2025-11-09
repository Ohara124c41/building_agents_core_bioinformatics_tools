# UdaciScan - Drug Repurposing Agent

UdaciScan is a retrieval-augmented research agent that answers drug-repurposing questions for target diseases. It first consults the local ChromaDB store seeded with PubMed abstracts, measures retrieval confidence, optionally augments knowledge with live PubMed records, extracts candidate drugs via an LLM, scores/ranks them deterministically, and emits structured briefs plus a JSONL trace for full reproducibility.

## Repository Layout

```
project/starter/
|-  config.py / config.yaml        # runtime settings (models, tau, scoring weights)
|-  run_udaciscan.py               # CLI entry point
|-  udaciscan/                     # agent package (agent, extraction, scoring, reporting, logging)
|-  vectorstore.py / llm_utils.py  # shared infrastructure
|-  data/chroma/                   # seeded Chroma vector store
|-  outputs/                       # generated briefs (created on demand)
|-  runs/                          # trajectory logs (created on demand)
|-  requirements.txt               # Python dependencies
\-  scripts/install_requirements.* # helper install scripts (Bash + PowerShell)
```

## Prerequisites

- Python 3.10+
- Access to the Udacity OpenAI-compatible endpoint
- `ls_action_space` directory (bundled one level up) for `query_pubmed`/`extract_pdf_content`

### Environment Variables

Create a `.env` file in `project/starter/` containing at least:

```
UDACITY_OPENAI_API_KEY=your_key_here
OPENAI_BASE_URL=https://openai.vocareum.com/v1
```

You may also store `NCBI_API_KEY` or `OMIM_API_KEY` for higher rate limits. Do **not** commit keys to the repo; export them at runtime instead (e.g., `setx UDACITY_OPENAI_API_KEY "voc-..."` on Windows).

## Installation

From `project/starter/`:

```bash
python -m venv .venv
source .venv/bin/activate        # or .venv\Scripts\Activate.ps1 on Windows
./scripts/install_requirements.sh
```

On PowerShell:

```powershell
python -m venv .venv
. .\.venv\Scripts\Activate.ps1
.\scripts\install_requirements.ps1
```

## Configuration

Edit `config.yaml` to set:

- email identifier for NCBI/Unpaywall
- retrieval depth `k`, confidence threshold `tau`, fallback limits
- scoring weights/bonus

CLI overrides (`--tau`, `--k`, `--live-fetch-n`) take precedence per run.

## Running the Agent

```
python3 run_udaciscan.py --diseases "Parkinson's disease" "NASH" "Glioblastoma"
# extended demo covering five targets:
python3 run_udaciscan.py --diseases "Parkinson's disease" "NASH" "Glioblastoma" "Idiopathic pulmonary fibrosis" "Amyotrophic lateral sclerosis"
```

For each disease UdaciScan writes:

- `outputs/brief_<disease>.json` (validates against `udaciscan.schema.RepurposingBrief`)
- `outputs/brief_<disease>.md` (ranked markdown summary with citations)
- `runs/trace_<timestamp>.jsonl` (retrieve -> evaluate -> live fetch -> rerank -> extract -> score -> synthesize)

## Testing / Validation

Lightweight smoke test:

```
python3 -m compileall .
```

End-to-end verification = run the CLI on >=3 diseases, inspect JSON/Markdown for grounded PMIDs, and confirm traces log confidence gating plus fallback behaviour.

## Deliverables Checklist

- Agent code (`udaciscan/`) with full pipeline
- Updated `config.yaml` (tau + scoring weights)
- Requirements + install scripts
- >=3 briefs (`outputs/`) and traces (`runs/`)
- `REPORT.md` summarizing method, tau selection, hallucination mitigations

## License
[License](../LICENSE.md)
