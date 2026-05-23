#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

export DOCKER_CLI_HINTS="${DOCKER_CLI_HINTS:-false}"

echo "==> make audit"
make audit

echo "==> make check"
make check

echo "==> repo hygiene"
make repo-hygiene

echo "==> frontend production build"
pnpm --dir frontend build

echo "==> performance profile"
make performance-profile

echo "==> fresh SQLite migration"
(
  cd backend
  rm -f .release-gate.sqlite
  BATON_DATABASE_URL="sqlite+aiosqlite:///./.release-gate.sqlite" uv run alembic upgrade head
  rm -f .release-gate.sqlite
)

echo "==> browser e2e"
make e2e

echo "==> frontend quality gate"
make frontend-quality

echo "==> release artifact freshness"
make release-artifacts

echo "==> demo pack and frontend build"
make demo

echo "==> mission pack schema validation"
make validate-mission-pack

echo "==> mission pack replay verification"
make verify-mission-pack-replay

echo "==> backup and restore drill"
make backup-restore-drill

echo "==> coordination benchmark"
make benchmark

echo "==> executable examples"
make examples

echo "==> docker compose config"
mkdir -p dist
docker compose config >dist/docker-compose.rendered.yml

echo "==> docker compose build"
docker compose build

echo "==> docker image scan"
make docker-image-scan

echo "==> docker runtime smoke"
make docker-smoke

echo "==> release evidence manifest"
python3 scripts/write_release_manifest.py

echo "==> release gate passed"
