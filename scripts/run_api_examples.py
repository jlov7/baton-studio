#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from baton_substrate.examples.api_examples import run_api_examples


def main() -> int:
    parser = argparse.ArgumentParser(description="Run executable API examples.")
    parser.add_argument("--out", type=Path, default=Path("../dist/examples/api-examples.json"))
    args = parser.parse_args()

    report = asyncio.run(run_api_examples(args.out))
    print(f"Wrote {args.out} with {len(report['examples'])} API examples")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
