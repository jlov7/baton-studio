# Release Evidence

`make release-gate` writes a machine-readable release manifest to `dist/release-evidence.json` and a matching SHA-256 file to `dist/release-evidence.sha256`.

The manifest records:

- current commit and working tree status
- Python, uv, Node, pnpm, Docker, and Docker Compose versions
- collected backend, MCP, and Playwright test counts
- gates included in the release sequence, including repo hygiene, release artifact freshness, performance profile, Docker image scan, Docker runtime smoke, frontend quality, mission pack schema, replay, backup/restore, benchmark, and examples gates
- hashes for UI screenshots, demo pack, repo hygiene report, release artifact freshness report, performance profile, Docker image scan, Docker runtime smoke, mission-pack replay report, backup/restore report, benchmark reports, executable example reports, and rendered Docker Compose config
- the release artifact report enforces diagram source freshness everywhere and screenshot git freshness on local release runs; CI validates screenshot integrity without requiring cross-OS PNG byte identity
- local Docker image IDs for backend and frontend builds

`dist/` is intentionally ignored. The manifest is a per-run evidence artifact, not a committed source file. Generate it from the exact commit being evaluated:

```bash
make release-gate
cat dist/release-evidence.json
shasum -a 256 -c dist/release-evidence.sha256
```

After a successful release gate, `make evidence` can regenerate only the manifest from the current artifacts.

Postgres compatibility is verified by the separate integration gate:

```bash
make postgres-smoke
```

It starts the Compose Postgres profile, runs Alembic against `postgresql+asyncpg`, and exercises concurrent baton claims against real row locks.

Fresh-clone reproducibility is verified by:

```bash
make fresh-clone-smoke
```

By default it clones the committed repo into a temporary workspace with isolated `HOME`, `XDG_CACHE_HOME`, Corepack, and pnpm state, then runs `make check` and `make demo`.
