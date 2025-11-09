"""Heuristic reranker for retrieved documents."""
from __future__ import annotations

import math
import re
from datetime import date
from typing import List

from .types import RetrievedDoc


def rerank_documents(query: str, docs: List[RetrievedDoc]) -> List[RetrievedDoc]:
    tokens = {t for t in re.split(r"\W+", query.lower()) if t}
    current_year = date.today().year
    for doc in docs:
        meta = doc.get("metadata") or {}
        year = 0
        try:
            year = int(meta.get("year", 0) or 0)
        except Exception:
            year = 0
        recency = 0.0
        if year:
            recency = max(0.0, 1.0 - (current_year - year) / 15.0)
        text = (doc.get("text") or "").lower()
        overlap = sum(1 for t in tokens if t in text)
        sim = 1.0 - float(doc.get("distance", 1.0) or 1.0)
        doc["rerank_score"] = sim + 0.03 * overlap + 0.05 * recency
    docs.sort(key=lambda d: d.get("rerank_score", 0.0), reverse=True)
    return docs
