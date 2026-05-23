#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


def run(command: list[str], cwd: Path = ROOT) -> str:
    completed = subprocess.run(
        command,
        cwd=cwd,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    return completed.stdout.strip()


def run_optional(command: list[str], cwd: Path = ROOT) -> str | None:
    try:
        return run(command, cwd)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_evidence(paths: list[Path]) -> dict[str, dict[str, Any]]:
    evidence: dict[str, dict[str, Any]] = {}
    for path in paths:
        if not path.exists():
            evidence[str(path.relative_to(ROOT))] = {"present": False}
            continue
        evidence[str(path.relative_to(ROOT))] = {
            "present": True,
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        }
    return evidence


def collected_tests(command: list[str], cwd: Path, pattern: str) -> int | None:
    output = run_optional(command, cwd)
    if output is None:
        return None
    match = re.search(pattern, output)
    return int(match.group(1)) if match else None


def docker_image(image: str) -> dict[str, str | None]:
    image_id = run_optional(["docker", "image", "ls", image, "--format", "{{.ID}}"])
    first_id = image_id.splitlines()[0] if image_id else None
    full_id = (
        run_optional(["docker", "image", "inspect", first_id, "--format", "{{.Id}}"])
        if first_id
        else None
    )
    return {"image": image, "id": full_id or first_id, "repo_digest": None}


def main() -> None:
    DIST.mkdir(exist_ok=True)
    manifest_path = DIST / "release-evidence.json"

    screenshot_paths = sorted((ROOT / "assets" / "ui").glob("*.png"))
    artifact_paths = screenshot_paths + [
        DIST / "demo_pack.zip",
        DIST / "repo-hygiene.json",
        DIST / "release-artifacts.json",
        DIST / "performance-profile.json",
        DIST / "docker-image-scan.json",
        DIST / "docker-smoke.json",
        DIST / "mission-pack-replay.json",
        DIST / "backup-restore-drill" / "backup-restore-report.json",
        DIST / "coordination-benchmark.json",
        DIST / "coordination-benchmark.md",
        DIST / "examples" / "api-examples.json",
        DIST / "examples" / "mcp-examples.json",
        DIST / "docker-compose.rendered.yml",
    ]

    manifest: dict[str, Any] = {
        "schema_version": 1,
        "generated_at": datetime.now(UTC).isoformat(),
        "source": "make release-gate",
        "git": {
            "commit": run(["git", "rev-parse", "HEAD"]),
            "branch": run_optional(["git", "branch", "--show-current"]),
            "status_short": run_optional(["git", "status", "--short"]),
        },
        "tool_versions": {
            "python": run_optional(["python3", "--version"]),
            "uv": run_optional(["uv", "--version"]),
            "node": run_optional(["node", "--version"]),
            "pnpm": run_optional(["pnpm", "--version"]),
            "docker": run_optional(["docker", "--version"]),
            "docker_compose": run_optional(["docker", "compose", "version"]),
        },
        "test_counts": {
            "backend_pytest": collected_tests(
                ["uv", "run", "pytest", "--collect-only", "-q"],
                ROOT / "backend",
                r"(\d+) tests collected",
            ),
            "mcp_pytest": collected_tests(
                ["uv", "run", "pytest", "--collect-only", "-q"],
                ROOT / "mcp_server",
                r"(\d+) tests collected",
            ),
            "frontend_playwright": collected_tests(
                ["pnpm", "exec", "playwright", "test", "--list"],
                ROOT / "frontend",
                r"Total: (\d+) tests",
            ),
            "frontend_quality": collected_tests(
                ["pnpm", "exec", "playwright", "test", "-c", "playwright.quality.config.ts", "--list"],
                ROOT / "frontend",
                r"Total: (\d+) tests",
            ),
        },
        "gates": [
            "make audit",
            "make check",
            "make repo-hygiene",
            "pnpm --dir frontend build",
            "make performance-profile",
            "fresh SQLite alembic upgrade head",
            "make e2e",
            "make frontend-quality",
            "make release-artifacts",
            "make demo",
            "make validate-mission-pack",
            "make verify-mission-pack-replay",
            "make backup-restore-drill",
            "make benchmark",
            "make examples",
            "docker compose config",
            "docker compose build",
            "make docker-image-scan",
            "make docker-smoke",
        ],
        "artifacts": file_evidence(artifact_paths),
        "docker_images": {
            "backend": docker_image("baton-substrate-studio-starter-pack-backend:latest"),
            "frontend": docker_image("baton-substrate-studio-starter-pack-frontend:latest"),
        },
    }

    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    (DIST / "release-evidence.sha256").write_text(
        f"{sha256(manifest_path)}  dist/release-evidence.json\n"
    )
    print(f"Wrote {manifest_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
