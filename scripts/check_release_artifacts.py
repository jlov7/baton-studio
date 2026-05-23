#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import struct
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
UI_DIR = ROOT / "assets" / "ui"
DIAGRAM_DIR = ROOT / "assets" / "diagrams"

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MIN_SCREENSHOT_BYTES = 20_000
MIN_SCREENSHOT_WIDTH = 1_000
MIN_SCREENSHOT_HEIGHT = 500
MIN_DIAGRAM_BYTES = 1_000


@dataclass(frozen=True)
class Finding:
    path: str
    check: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"path": self.path, "check": self.check, "message": self.message}


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def referenced_release_assets() -> set[Path]:
    text = README.read_text()
    references: set[Path] = set()
    for match in re.finditer(r"!\[[^\]]*]\((assets/(?:ui|diagrams)/[^)\s]+)\)", text):
        references.add(ROOT / match.group(1))
    return references


def git_status(paths: list[Path]) -> list[str]:
    command = ["git", "status", "--porcelain", "--", *(str(path.relative_to(ROOT)) for path in paths)]
    completed = subprocess.run(
        command,
        cwd=ROOT,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    return [line for line in completed.stdout.splitlines() if line.strip()]


def git_last_changed(path: Path) -> int | None:
    completed = subprocess.run(
        ["git", "log", "-1", "--format=%ct", "--", str(path.relative_to(ROOT))],
        cwd=ROOT,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    output = completed.stdout.strip()
    return int(output) if output else None


def png_dimensions(path: Path) -> tuple[int, int]:
    with path.open("rb") as handle:
        signature = handle.read(8)
        if signature != PNG_SIGNATURE:
            raise ValueError("file does not start with a PNG signature")
        chunk_length = handle.read(4)
        chunk_type = handle.read(4)
        if len(chunk_length) != 4 or chunk_type != b"IHDR":
            raise ValueError("PNG IHDR chunk is missing")
        width, height = struct.unpack(">II", handle.read(8))
    return width, height


def check_png(path: Path) -> list[Finding]:
    findings: list[Finding] = []
    stat = path.stat()
    if stat.st_size < MIN_SCREENSHOT_BYTES:
        findings.append(
            Finding(
                rel(path),
                "png_size",
                f"screenshot is only {stat.st_size} bytes; expected at least {MIN_SCREENSHOT_BYTES}",
            )
        )
        return findings
    try:
        width, height = png_dimensions(path)
    except ValueError as error:
        findings.append(Finding(rel(path), "png_signature", str(error)))
        return findings
    if width < MIN_SCREENSHOT_WIDTH or height < MIN_SCREENSHOT_HEIGHT:
        findings.append(
            Finding(
                rel(path),
                "png_dimensions",
                f"screenshot is {width}x{height}; expected at least {MIN_SCREENSHOT_WIDTH}x{MIN_SCREENSHOT_HEIGHT}",
            )
        )
    return findings


def check_svg(path: Path) -> list[Finding]:
    findings: list[Finding] = []
    stat = path.stat()
    text = path.read_text(errors="replace")
    if stat.st_size < MIN_DIAGRAM_BYTES:
        findings.append(
            Finding(
                rel(path),
                "svg_size",
                f"diagram is only {stat.st_size} bytes; expected at least {MIN_DIAGRAM_BYTES}",
            )
        )
    if "<svg" not in text:
        findings.append(Finding(rel(path), "svg_root", "diagram does not contain an <svg> root"))
    lower = text.lower()
    if "syntax error" in lower or "parse error" in lower:
        findings.append(Finding(rel(path), "svg_parse_error", "diagram contains a Mermaid parse error"))
    return findings


def default_strict_screenshot_git() -> bool:
    return os.environ.get("CI", "").lower() not in {"1", "true", "yes"}


def validate_artifacts(*, strict_screenshot_git: bool) -> dict[str, Any]:
    findings: list[Finding] = []
    references = referenced_release_assets()
    diagram_sources = sorted(DIAGRAM_DIR.glob("*.mmd"))
    diagram_outputs = sorted(DIAGRAM_DIR.glob("*.svg"))
    screenshots = sorted(path for path in UI_DIR.glob("*.png") if path.is_file())

    for path in sorted(references):
        if not path.exists():
            findings.append(Finding(rel(path), "reference_exists", "README references a missing release artifact"))

    for source in diagram_sources:
        output = source.with_suffix(".svg")
        if not output.exists():
            findings.append(Finding(rel(output), "diagram_pair", f"missing rendered SVG for {rel(source)}"))
            continue
        source_changed = git_last_changed(source)
        output_changed = git_last_changed(output)
        if source_changed is not None and output_changed is not None and source_changed > output_changed:
            findings.append(
                Finding(
                    rel(output),
                    "diagram_freshness",
                    f"{rel(source)} changed after the rendered SVG; run ./scripts/render_diagrams.sh",
                )
            )

    source_names = {path.with_suffix("").name for path in diagram_sources}
    for output in diagram_outputs:
        if output.with_suffix("").name not in source_names:
            findings.append(Finding(rel(output), "diagram_pair", "rendered diagram has no matching .mmd source"))
        findings.extend(check_svg(output))

    if not screenshots:
        findings.append(Finding(rel(UI_DIR), "screenshot_presence", "no release screenshots were found"))
    for screenshot in screenshots:
        findings.extend(check_png(screenshot))

    dirty_paths = [DIAGRAM_DIR]
    if strict_screenshot_git:
        dirty_paths.append(UI_DIR)
    dirty_entries = git_status(dirty_paths)
    for entry in dirty_entries:
        findings.append(
            Finding(
                entry[3:] if len(entry) > 3 else entry,
                "git_freshness",
                f"release artifact is not committed cleanly: {entry}",
            )
        )

    return {
        "schema_version": 1,
        "ok": not findings,
        "strict_screenshot_git": strict_screenshot_git,
        "referenced_assets": sorted(rel(path) for path in references),
        "diagrams": {
            "sources": [rel(path) for path in diagram_sources],
            "rendered": [rel(path) for path in diagram_outputs],
        },
        "screenshots": [
            {
                "path": rel(path),
                "bytes": path.stat().st_size,
                "dimensions": list(png_dimensions(path)),
            }
            for path in screenshots
        ],
        "dirty_entries": dirty_entries,
        "findings": [finding.as_dict() for finding in findings],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate generated release screenshots and diagrams.")
    parser.add_argument("--out", type=Path, default=ROOT / "dist" / "release-artifacts.json")
    parser.add_argument(
        "--strict-screenshot-git",
        action=argparse.BooleanOptionalAction,
        default=default_strict_screenshot_git(),
        help="Fail if generated PNG screenshots differ from git. Defaults off in CI to avoid cross-OS raster drift.",
    )
    args = parser.parse_args()

    report = validate_artifacts(strict_screenshot_git=args.strict_screenshot_git)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    if not report["ok"]:
        print(json.dumps(report["findings"], indent=2))
        raise SystemExit(1)
    print(f"Release artifacts fresh: {len(report['screenshots'])} screenshots, {len(report['diagrams']['rendered'])} diagrams")


if __name__ == "__main__":
    main()
