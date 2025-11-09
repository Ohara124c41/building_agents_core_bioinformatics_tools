"""CLI entry point for UdaciScan."""
from __future__ import annotations

import argparse
from typing import List

from udaciscan.agent import UdaciScanAgent


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="UdaciScan drug repurposing agent")
    parser.add_argument(
        "--diseases",
        nargs="+",
        required=True,
        help="One or more disease names to investigate.",
    )
    parser.add_argument(
        "--output-dir",
        default="outputs",
        help="Directory for JSON/Markdown briefs.",
    )
    parser.add_argument(
        "--trace-dir",
        default="runs",
        help="Directory for JSONL trajectory logs.",
    )
    parser.add_argument(
        "--tau",
        type=float,
        default=None,
        help="Override the confidence threshold tau.",
    )
    parser.add_argument(
        "--k",
        type=int,
        default=None,
        help="Override retrieval depth k.",
    )
    parser.add_argument(
        "--live-fetch-n",
        type=int,
        default=None,
        help="Override number of live PubMed records fetched when falling back.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    agent = UdaciScanAgent()
    if args.tau is not None:
        agent.settings.tau = float(args.tau)
    if args.k is not None:
        agent.settings.k = int(args.k)
    if args.live_fetch_n is not None:
        agent.settings.live_fetch_n = int(args.live_fetch_n)

    for disease in args.diseases:
        print(f"=== Running UdaciScan for {disease} ===")
        result = agent.run(
            disease,
            output_dir=args.output_dir,
            trace_dir=args.trace_dir,
        )
        print(f"JSON: {result['json']}")
        print(f"Markdown: {result['markdown']}")
        print(f"Trace: {result['trace']}")


if __name__ == "__main__":
    main()
