#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from baton_substrate.ops.backup_restore import run_backup_restore_drill


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the SQLite and mission-pack restore drill.")
    parser.add_argument("--out", type=Path, default=Path("../dist/backup-restore-drill"))
    args = parser.parse_args()

    report = asyncio.run(run_backup_restore_drill(args.out))
    print(f"Backup/restore drill passed for {report['mission_id']}")
    print(args.out / "backup-restore-report.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
