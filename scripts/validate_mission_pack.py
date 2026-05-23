#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import zipfile
from collections.abc import Iterable
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from baton_substrate.event_taxonomy import validate_event_payload


def _load_pack(path: Path) -> dict[str, Any]:
    with path.open("rb") as handle, zipfile.ZipFile(handle, "r") as archive:
        names = set(archive.namelist())
        if names != {"mission_pack.json"}:
            raise ValueError("mission pack must contain only mission_pack.json")
        raw = archive.read("mission_pack.json")
    pack = json.loads(raw)
    if not isinstance(pack, dict):
        raise ValueError("mission pack root must be an object")
    return pack


def _path(error_path: Iterable[object]) -> str:
    parts = [str(part) for part in error_path]
    return ".".join(parts) if parts else "<root>"


def validate_pack(path: Path) -> list[str]:
    schema_resource = resources.files("baton_substrate.contracts").joinpath(
        "mission_pack.schema.json"
    )
    schema = json.loads(schema_resource.read_text())
    Draft202012Validator.check_schema(schema)
    pack = _load_pack(path)

    validator = Draft202012Validator(schema)
    failures = [
        f"{_path(error.absolute_path)}: {error.message}"
        for error in sorted(validator.iter_errors(pack), key=lambda item: list(item.absolute_path))
    ]

    for index, event in enumerate(pack.get("events", [])):
        if not isinstance(event, dict):
            continue
        event_type = event.get("type")
        payload = event.get("payload")
        if isinstance(event_type, str) and isinstance(payload, dict):
            try:
                validate_event_payload(event_type, payload)
            except ValueError as exc:
                failures.append(f"events.{index}.payload: {exc}")
    return failures


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: validate_mission_pack.py <mission_pack.zip>", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    failures = validate_pack(path)
    if failures:
        print(f"{path}: mission pack validation failed", file=sys.stderr)
        for failure in failures:
            print(f"- {failure}", file=sys.stderr)
        return 1
    print(f"{path}: mission pack schema valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
