#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

from baton_substrate.research.coordination_benchmark import render_markdown, run_benchmark


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the deterministic coordination benchmark.")
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    result = run_benchmark(args.tasks)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    args.report.write_text(render_markdown(result) + "\n")
    print(f"Wrote {args.out}")
    print(f"Wrote {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
