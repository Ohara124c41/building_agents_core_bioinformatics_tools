"""Simple trajectory logger for UdaciScan."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from .utils import ensure_dir, iso_timestamp


class TraceLogger:
    def __init__(self, disease: str, trace_dir: str | Path = "runs"):
        ensure_dir(trace_dir)
        stamp = iso_timestamp()
        self.path = Path(trace_dir) / f"trace_{stamp}.jsonl"
        self.events: List[Dict[str, Any]] = []
        self.disease = disease
        self.start_time = datetime.utcnow().isoformat() + "Z"

    def log(self, step: str, **info: Any) -> None:
        event = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "disease": self.disease,
            "step": step,
            **info,
        }
        self.events.append(event)

    def flush(self) -> None:
        with self.path.open("w", encoding="utf-8") as fh:
            for event in self.events:
                fh.write(json.dumps(event) + "\n")
