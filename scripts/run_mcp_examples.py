#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))

from example_runner import run_mcp_examples  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run executable MCP examples.")
    parser.add_argument("--out", type=Path, default=Path("../dist/examples/mcp-examples.json"))
    args = parser.parse_args()

    report = asyncio.run(run_mcp_examples(args.out))
    print(f"Wrote {args.out} with {len(report['examples'])} MCP examples")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
