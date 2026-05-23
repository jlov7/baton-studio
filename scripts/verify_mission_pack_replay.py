#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from baton_substrate.ops.mission_pack_verifier import verify_mission_pack_bytes


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify deterministic Baton mission-pack replay.")
    parser.add_argument("mission_pack", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    report = verify_mission_pack_bytes(args.mission_pack.read_bytes())
    payload = report.to_dict()

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")

    print(json.dumps(payload, indent=2, sort_keys=True))
    if not report.ok:
        print(f"{args.mission_pack}: mission pack replay verification failed", file=sys.stderr)
        for failure in report.failures:
            print(f"- {failure}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
