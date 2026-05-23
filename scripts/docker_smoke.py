#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import time
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FALLBACK_IMAGES = {
    "backend": "baton-substrate-studio-starter-pack-backend:latest",
    "frontend": "baton-substrate-studio-starter-pack-frontend:latest",
}
COMPOSE_IMAGE_SUFFIXES = {
    "backend": "-backend",
    "frontend": "-frontend",
}
FRONTEND_ROUTES = ("/", "/graph", "/world", "/timeline", "/export", "/mission")


@dataclass(frozen=True)
class FetchResult:
    url: str
    status: int
    bytes: int


def _run(command: list[str], check: bool = True) -> str:
    completed = subprocess.run(
        command,
        cwd=ROOT,
        check=False,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if check and completed.returncode != 0:
        raise RuntimeError(f"{' '.join(command)} failed:\n{completed.stdout}")
    return completed.stdout.strip()


def _compose_images() -> dict[str, str]:
    images = dict(FALLBACK_IMAGES)
    configured = _run(["docker", "compose", "config", "--images"], check=False)
    for name, suffix in COMPOSE_IMAGE_SUFFIXES.items():
        for image in [line.strip() for line in configured.splitlines() if line.strip()]:
            if image.partition(":")[0].endswith(suffix):
                images[name] = image
                break
    return images


def _mapped_port(container_id: str, container_port: int) -> int:
    raw = _run(["docker", "port", container_id, f"{container_port}/tcp"])
    host_port = raw.rsplit(":", 1)[-1]
    return int(host_port)


def _fetch(url: str) -> FetchResult:
    with urllib.request.urlopen(url, timeout=2) as response:
        body = response.read()
        return FetchResult(url=url, status=response.status, bytes=len(body))


def _wait_for(url: str, attempts: int = 30) -> FetchResult:
    last_error: Exception | None = None
    for _ in range(attempts):
        try:
            return _fetch(url)
        except Exception as exc:  # noqa: BLE001 - report the last readiness failure.
            last_error = exc
            time.sleep(1)
    raise RuntimeError(f"Timed out waiting for {url}: {last_error}")


def _start_backend(image: str) -> str:
    return _run(
        [
            "docker",
            "run",
            "-d",
            "-e",
            "BATON_ENV=production",
            "-e",
            "BATON_API_KEY=docker-smoke-key",
            "-e",
            "BATON_CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000",
            "-e",
            "BATON_DATABASE_URL=sqlite+aiosqlite:////tmp/baton-smoke.sqlite",
            "-p",
            "127.0.0.1::8787",
            image,
        ]
    )


def _start_frontend(image: str) -> str:
    return _run(
        [
            "docker",
            "run",
            "-d",
            "-p",
            "127.0.0.1::3000",
            image,
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke-test built Baton Docker images.")
    parser.add_argument("--out", type=Path, default=ROOT / "dist" / "docker-smoke.json")
    args = parser.parse_args()

    out_path = args.out if args.out.is_absolute() else ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    backend_id = ""
    frontend_id = ""
    images = _compose_images()
    try:
        backend_id = _start_backend(images["backend"])
        frontend_id = _start_frontend(images["frontend"])
        backend_port = _mapped_port(backend_id, 8787)
        frontend_port = _mapped_port(frontend_id, 3000)

        backend_ready = _wait_for(f"http://127.0.0.1:{backend_port}/ready")
        frontend_results = [
            _wait_for(f"http://127.0.0.1:{frontend_port}{route}") for route in FRONTEND_ROUTES
        ]

        failures = [
            result.url
            for result in [backend_ready, *frontend_results]
            if result.status != 200 or result.bytes < 20
        ]
        report: dict[str, Any] = {
            "schema_version": 1,
            "ok": not failures,
            "backend": {
                "image": images["backend"],
                "container_id": backend_id[:12],
                "host_port": backend_port,
                "ready": asdict(backend_ready),
            },
            "frontend": {
                "image": images["frontend"],
                "container_id": frontend_id[:12],
                "host_port": frontend_port,
                "routes": [asdict(result) for result in frontend_results],
            },
            "failures": failures,
            "claim_boundary": (
                "Local Docker runtime smoke for backend readiness and static frontend deep links. "
                "This is not a deployed environment health check or browser E2E replacement."
            ),
        }
    finally:
        if frontend_id:
            _run(["docker", "rm", "-f", frontend_id], check=False)
        if backend_id:
            _run(["docker", "rm", "-f", backend_id], check=False)

    out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
