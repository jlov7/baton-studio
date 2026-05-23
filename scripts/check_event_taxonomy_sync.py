#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "backend" / "baton_substrate" / "contracts" / "event_taxonomy.json"
FRONTEND_COPY = ROOT / "frontend" / "src" / "lib" / "events" / "event_taxonomy.json"


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    if load(SOURCE) != load(FRONTEND_COPY):
        print(
            "Event taxonomy mirror is stale. Update "
            "frontend/src/lib/events/event_taxonomy.json from the backend contract.",
            file=sys.stderr,
        )
        return 1
    print("Event taxonomy mirror is in sync")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
