"""Reporting helpers for UdaciScan."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, List

from .schema import RepurposingBrief
from .utils import ensure_dir, slugify


def render_markdown(brief: RepurposingBrief) -> str:
    lines: List[str] = []
    lines.append(f"# UdaciScan Repurposing Brief - {brief.disease}")
    lines.append("")
    lines.append(f"**Generated:** {brief.generated_at.isoformat()} UTC")
    lines.append(f"**Confidence:** {brief.confidence:.2f}")
    lines.append("")
    lines.append("## Candidates")
    lines.append("")
    if not brief.candidates:
        lines.append("_No actionable candidates surfaced._")
    for cand in brief.candidates:

        pmid_str = ", ".join(f"PMID:{p}" for p in cand.pmids)
        context_bits = [
            f"{ctx.model.replace('_', ' ')} / {ctx.outcome.replace('_', ' ')}"
            for ctx in cand.contexts
        ]
        context_str = "; ".join(context_bits) if context_bits else "n/a"
        mech_terms = ", ".join(cand.mechanism_terms) if cand.mechanism_terms else "n/a"
        lines.append(f"### {cand.rank}. {cand.drug_name} (score {cand.score:.2f})")
        lines.append(f"- **Evidence tier:** {cand.evidence_tier}")
        lines.append(f"- **Mechanism:** {cand.mechanism}")
        lines.append(f"- **Mechanism terms:** {mech_terms}")
        lines.append(f"- **Contexts:** {context_str}")
        lines.append(f"- **Rationale:** {cand.rationale}")
        lines.append(f"- **Citations:** {pmid_str}")
        lines.append("")
    lines.append("## Methods & Limitations")
    lines.append("")
    lines.append(brief.method_summary)
    lines.append("")
    if brief.limitations:
        for lim in brief.limitations:
            lines.append(f"- {lim}")
    else:
        lines.append("- Limited by available seed corpus.")
    return "\n".join(lines).strip() + "\n"


def save_outputs(
    brief: RepurposingBrief,
    *,
    output_dir: str | Path = "outputs",
) -> tuple[Path, Path]:
    ensure_dir(output_dir)
    slug = slugify(brief.disease)
    json_path = Path(output_dir) / f"brief_{slug}.json"
    md_path = Path(output_dir) / f"brief_{slug}.md"
    json_path.write_text(brief.model_dump_json(indent=2))
    md_path.write_text(render_markdown(brief))
    return json_path, md_path
