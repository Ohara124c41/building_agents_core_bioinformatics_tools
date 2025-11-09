"""Live PubMed fetch + upsert logic."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Tuple

from config import load_settings
from llm_utils import embed
from vectorstore import get_vs, upsert_documents

STARTER_ROOT = Path(__file__).resolve().parents[1]  # .../project/starter
PROJECT_ROOT = STARTER_ROOT.parent  # .../project
REPO_ROOT = Path(__file__).resolve().parents[3]  # repo root containing ls_action_space

for candidate in {str(STARTER_ROOT), str(PROJECT_ROOT), str(REPO_ROOT)}:
    if candidate not in sys.path:
        sys.path.append(candidate)

try:
    from ls_action_space.action_space import query_pubmed, extract_pdf_content
except ImportError as exc:  # pragma: no cover
    raise RuntimeError(
        "ls_action_space package not found. Ensure the repo root is on PYTHONPATH."
    ) from exc

settings = load_settings()


def _compose_text(record: Dict[str, object], pdf_text: str) -> str:
    parts = [
        str(record.get("title") or ""),
        str(record.get("abstract") or ""),
    ]
    if pdf_text:
        parts.append(pdf_text)
    mesh_terms = record.get("mesh_terms") or []
    if mesh_terms:
        parts.append("MeSH: " + ", ".join(mesh_terms))
    return "\n\n".join([p for p in parts if p]).strip()


def _fetch_pdf(doi: str | None) -> str:
    if not doi:
        return ""
    try:
        return extract_pdf_content(doi) or ""
    except Exception:
        return ""


def fetch_live_and_upsert(query: str, n: int) -> Tuple[int, List[str]]:
    """Fetch new docs from PubMed, upsert into Chroma, and return count + PMIDs."""
    records = query_pubmed(query, max_results=n, include_mesh=True)
    if not records:
        return 0, []

    ids: List[str] = []
    docs: List[str] = []
    metas: List[Dict[str, object]] = []
    for rec in records:
        pmid = str(rec.get("pmid") or "").strip()
        if not pmid:
            continue
        pdf_text = _fetch_pdf(rec.get("doi"))
        text = _compose_text(rec, pdf_text)
        if not text:
            continue
        ids.append(f"PMID:{pmid}")
        mesh_terms = rec.get("mesh_terms") or []
        mesh_value = ", ".join(mesh_terms) if mesh_terms else None
        metas.append(
            {
                "pmid": pmid,
                "title": rec.get("title"),
                "year": rec.get("year"),
                "journal": rec.get("journal"),
                "doi": rec.get("doi"),
                "mesh": mesh_value,
                "source": "pubmed_live",
            }
        )
        docs.append(text)

    if not docs:
        return 0, []

    embeddings = embed(docs)
    collection = get_vs(settings.chroma_path, settings.collection)
    upsert_documents(
        collection,
        ids=ids,
        documents=docs,
        metadatas=metas,
        embeddings=embeddings,
    )
    pmids = [meta["pmid"] for meta in metas if meta.get("pmid")]
    return len(docs), pmids
