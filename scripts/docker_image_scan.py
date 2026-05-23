#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

TRIVY_IMAGE = "aquasec/trivy:0.70.0@sha256:be1190afcb28352bfddc4ddeb71470835d16462af68d310f9f4bca710961a41e"
FALLBACK_IMAGES = {
    "backend": "baton-substrate-studio-starter-pack-backend:latest",
    "frontend": "baton-substrate-studio-starter-pack-frontend:latest",
}
COMPOSE_IMAGE_SUFFIXES = {
    "backend": "-backend",
    "frontend": "-frontend",
}
SEVERITIES = ("CRITICAL", "HIGH")


@dataclass(frozen=True)
class ImageScanSummary:
    name: str
    image: str
    image_id: str
    report_path: str
    critical_count: int
    high_count: int
    vulnerability_count: int
    ok: bool


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=ROOT,
        check=False,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )


def _image_id(image: str) -> str:
    completed = _run(["docker", "image", "inspect", image, "--format", "{{.Id}}"])
    if completed.returncode != 0:
        raise RuntimeError(f"docker image inspect failed for {image}:\n{completed.stdout}")
    return completed.stdout.strip()


def _scan_image(name: str, image: str, out_dir: Path, cache_dir: Path) -> ImageScanSummary:
    report_path = out_dir / f"{name}.json"
    completed = _run(
        [
            "docker",
            "run",
            "--rm",
            "-v",
            "/var/run/docker.sock:/var/run/docker.sock",
            "-v",
            f"{cache_dir}:/root/.cache/",
            "-v",
            f"{out_dir}:/reports",
            TRIVY_IMAGE,
            "image",
            "--scanners",
            "vuln",
            "--severity",
            ",".join(SEVERITIES),
            "--format",
            "json",
            "--output",
            f"/reports/{report_path.name}",
            image,
        ]
    )
    if completed.returncode != 0:
        raise RuntimeError(f"Trivy scan failed for {image}:\n{completed.stdout}")
    if not report_path.exists():
        raise RuntimeError(f"Trivy scan did not write expected report: {report_path}")

    report = json.loads(report_path.read_text())
    vulnerabilities = [
        vulnerability
        for result in report.get("Results", [])
        for vulnerability in result.get("Vulnerabilities", []) or []
    ]
    critical_count = sum(1 for item in vulnerabilities if item.get("Severity") == "CRITICAL")
    high_count = sum(1 for item in vulnerabilities if item.get("Severity") == "HIGH")
    vulnerability_count = critical_count + high_count

    return ImageScanSummary(
        name=name,
        image=image,
        image_id=_image_id(image),
        report_path=str(report_path.relative_to(ROOT)),
        critical_count=critical_count,
        high_count=high_count,
        vulnerability_count=vulnerability_count,
        ok=vulnerability_count == 0,
    )


def _parse_images(raw_images: list[str]) -> dict[str, str]:
    images = _compose_images()
    for raw in raw_images:
        name, separator, image = raw.partition("=")
        if not separator or not name or not image:
            raise ValueError("--image must use name=image syntax")
        images[name] = image
    return images


def _compose_images() -> dict[str, str]:
    images = dict(FALLBACK_IMAGES)
    completed = _run(["docker", "compose", "config", "--images"])
    if completed.returncode != 0:
        return images
    configured_images = [line.strip() for line in completed.stdout.splitlines() if line.strip()]
    for name, suffix in COMPOSE_IMAGE_SUFFIXES.items():
        for image in configured_images:
            if image.partition(":")[0].endswith(suffix):
                images[name] = image
                break
    return images


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan built Docker images for high/critical CVEs.")
    parser.add_argument("--out", type=Path, default=ROOT / "dist" / "docker-image-scan.json")
    parser.add_argument("--image", action="append", default=[], help="Override or add name=image target.")
    args = parser.parse_args()

    images = _parse_images(args.image)
    out_path = args.out if args.out.is_absolute() else ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report_dir = out_path.parent / "docker-image-scan"
    cache_dir = out_path.parent / ".trivy-cache"
    report_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    scans = [_scan_image(name, image, report_dir, cache_dir) for name, image in sorted(images.items())]
    report: dict[str, Any] = {
        "schema_version": 1,
        "ok": all(scan.ok for scan in scans),
        "scanner": {
            "name": "trivy",
            "image": TRIVY_IMAGE,
            "severities": list(SEVERITIES),
            "scanners": ["vuln"],
        },
        "images": [asdict(scan) for scan in scans],
        "claim_boundary": (
            "Local Docker image known-CVE scan for built Baton backend and frontend images. "
            "This is not registry admission control, provenance attestation, or zero-day detection."
        ),
    }
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
