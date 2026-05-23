SHELL := /bin/bash

.PHONY: dev backend frontend check audit test e2e demo frontend-quality validate-mission-pack verify-mission-pack-replay repo-hygiene release-artifacts performance-profile docker-image-scan docker-smoke backup-restore-drill benchmark examples release-gate evidence postgres-smoke fresh-clone-smoke clean

dev:
	@echo "Starting backend + frontend..."
	$(MAKE) -j2 backend frontend

backend:
	cd backend && uv sync --dev && uv run uvicorn baton_substrate.api.main:app --reload --port 8787

frontend:
	cd frontend && pnpm install --frozen-lockfile && pnpm dev

check:
	python3 scripts/check_event_taxonomy_sync.py
	cd backend && uv sync --extra dev && uv run ruff check . && uv run ruff format --check . && uv run mypy baton_substrate && uv run pytest -q
	cd frontend && pnpm install --frozen-lockfile && pnpm audit --audit-level moderate && pnpm lint && pnpm typecheck
	cd mcp_server && uv sync --extra dev && uv run pytest -q

audit:
	cd backend && uv sync --extra dev && bash -lc 'uv run --with pip-audit pip-audit --strict --disable-pip --no-deps -r <(uv export --extra dev --no-hashes --no-emit-project --format requirements.txt)'
	cd frontend && pnpm install --frozen-lockfile && pnpm audit --audit-level moderate
	cd mcp_server && uv sync --extra dev && bash -lc 'uv run --with pip-audit pip-audit --strict --disable-pip --no-deps -r <(uv export --extra dev --no-hashes --no-emit-project --format requirements.txt)'

test:
	cd backend && uv sync --extra dev && uv run pytest -q

e2e:
	cd frontend && pnpm install --frozen-lockfile && pnpm exec playwright install chromium && pnpm e2e

frontend-quality:
	cd frontend && pnpm install --frozen-lockfile && pnpm build && pnpm budget && pnpm exec playwright install chromium firefox webkit && pnpm quality

validate-mission-pack:
	cd backend && uv sync --extra dev && uv run python ../scripts/validate_mission_pack.py ../dist/demo_pack.zip

verify-mission-pack-replay:
	cd backend && uv sync --extra dev && uv run python ../scripts/verify_mission_pack_replay.py ../dist/demo_pack.zip --out ../dist/mission-pack-replay.json

repo-hygiene:
	python3 scripts/repo_hygiene.py --out dist/repo-hygiene.json

release-artifacts:
	python3 scripts/check_release_artifacts.py --out dist/release-artifacts.json

performance-profile:
	cd frontend && pnpm install --frozen-lockfile && pnpm build
	cd backend && uv sync --extra dev && uv run python ../scripts/write_performance_profile.py --out ../dist/performance-profile.json

docker-image-scan:
	python3 scripts/docker_image_scan.py --out dist/docker-image-scan.json

docker-smoke:
	python3 scripts/docker_smoke.py --out dist/docker-smoke.json

backup-restore-drill:
	cd backend && uv sync --extra dev && uv run python ../scripts/backup_restore_drill.py --out ../dist/backup-restore-drill

benchmark:
	cd backend && uv sync --extra dev && uv run python ../scripts/run_coordination_benchmark.py --tasks ../benchmarks/coordination/tasks.json --out ../dist/coordination-benchmark.json --report ../dist/coordination-benchmark.md

examples:
	cd backend && uv sync --extra dev && uv run python ../scripts/run_api_examples.py --out ../dist/examples/api-examples.json
	cd mcp_server && uv sync --extra dev && uv run python ../scripts/run_mcp_examples.py --out ../dist/examples/mcp-examples.json

demo:
	cd backend && uv sync --extra dev && uv run python -m baton_substrate.scripts.run_demo --out ../dist
	cd frontend && pnpm install --frozen-lockfile && pnpm build

release-gate:
	./scripts/release_gate.sh

evidence:
	python3 scripts/write_release_manifest.py

postgres-smoke:
	./scripts/postgres_smoke.sh

fresh-clone-smoke:
	./scripts/fresh_clone_smoke.sh

clean:
	rm -rf backend/.venv backend/*.sqlite frontend/node_modules frontend/.next dist
