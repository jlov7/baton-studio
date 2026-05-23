# Docker Image Scan

`make docker-image-scan` scans the built backend and frontend Docker images with Trivy and writes `dist/docker-image-scan.json`.

The scan expects `docker compose build` to have produced the backend and frontend images reported by `docker compose config --images`. The exact names can vary by Compose project name, so the scanner discovers images ending in:

- `-backend`
- `-frontend`

The gate fails on any high or critical known CVE in those built application images. Per-image raw reports are written under `dist/docker-image-scan/`.

The current runtime images are intentionally small:

- backend: `python:3.12-alpine`
- frontend: static `next export` output served by `nginx:1.29-alpine`

The frontend runtime does not ship the Next.js server or Node dependency tree. This keeps the public container surface aligned with the actual client-side product.

`make docker-smoke` runs the same built images on random host ports and writes `dist/docker-smoke.json`. It checks backend `/ready` and direct frontend routes for `/`, `/graph`, `/world`, `/timeline`, `/export`, and `/mission`.

Claim boundary: this is local known-CVE scanning plus local runtime smoke for built images. It is not registry admission control, provenance attestation, signed SBOM enforcement, zero-day detection, deployed-environment health checking, or browser E2E replacement.
