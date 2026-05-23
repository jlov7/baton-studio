#!/usr/bin/env bash
set -euo pipefail

POSTGRES_PORT="${POSTGRES_PORT:-54329}"
POSTGRES_URL="${BATON_POSTGRES_SMOKE_URL:-postgresql+asyncpg://baton:baton@127.0.0.1:${POSTGRES_PORT}/baton}"

echo "==> starting Postgres smoke dependency"
POSTGRES_PORT="${POSTGRES_PORT}" docker compose --profile postgres up -d postgres

echo "==> waiting for Postgres readiness"
for _ in $(seq 1 60); do
  if docker compose --profile postgres exec -T postgres pg_isready -U baton -d baton >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

docker compose --profile postgres exec -T postgres pg_isready -U baton -d baton >/dev/null

echo "==> running Alembic migrations on Postgres"
(
  cd backend
  BATON_DATABASE_URL="${POSTGRES_URL}" uv run alembic upgrade head
)

echo "==> running Postgres row-lock smoke"
(
  cd backend
  BATON_DATABASE_URL="${POSTGRES_URL}" uv run python ../scripts/postgres_smoke.py
)
