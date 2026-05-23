# Baton Studio

Local-first agent operations room: a shared substrate for multi-agent work with a typed world model, causal graph, energy budget, baton arbitration, replayable events, import/export, MCP, and a production-hardened control-room UI.

[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Node](https://img.shields.io/badge/node-20%2B-339933?logo=node.js&logoColor=white)](https://nodejs.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow)](LICENSE)

## Why It Exists

Most agent systems lose the plot because state is scattered across prompts, logs, scratch files, and tool calls. Baton Studio gives agents and humans one shared operational substrate:

- **World model**: typed entities with immutable versions
- **Causal graph**: evidence, decisions, plans, artifacts, and invalidation edges
- **Baton arbitration**: one writer at a time for high-consequence commits
- **Energy budget**: explicit spend/lease pressure instead of hidden agent churn
- **Event replay**: append-only timeline for debugging and audit
- **MCP surface**: agents can read, propose, claim, commit, and spend through tools

The default mode is frictionless and local. Production mode adds scoped bearer tokens, CORS hardening, security headers, readiness checks, and metrics without requiring a cloud dependency.

## Screens

### Mission Control

![Mission Control](assets/ui/mission-control.png)

### World Model

![World Model](assets/ui/world-model.png)

### Causal Graph

![Causal Graph](assets/ui/causal-graph.png)

## Quickstart

Prerequisites:

- Python 3.11+
- [uv](https://docs.astral.sh/uv/)
- Node 20+
- [pnpm](https://pnpm.io/)

```bash
git clone https://github.com/jlov7/baton-studio.git
cd baton-studio
make dev
```

Open [http://localhost:3000](http://localhost:3000), click `Load Demo Mission`, then inspect Mission, World, Graph, Timeline, and Export.

If port `3000` is occupied:

```bash
cd frontend
NEXT_PUBLIC_API_URL=http://127.0.0.1:8787 \
NEXT_PUBLIC_WS_URL=ws://127.0.0.1:8787 \
pnpm exec next dev -p 3100
```

## Commands

```bash
make dev      # backend + frontend in watch mode
make check    # backend ruff/format/full mypy/tests + frontend audit/lint/typecheck + MCP tests
make audit    # backend, frontend, and MCP dependency vulnerability audit
make repo-hygiene # tracked-file secret scan + local docs links + GitHub Actions policy
make release-artifacts # diagram freshness + screenshot integrity; local runs catch PNG drift
make performance-profile # frontend bundle and in-process backend API timing profile
make docker-image-scan # high/critical CVE scan for built backend/frontend images
make docker-smoke # random-port runtime smoke for built backend/frontend images
make e2e      # self-started Playwright suite with isolated test DB; refreshes assets/ui/*.png
make demo     # writes dist/demo_pack.zip and builds the frontend
make frontend-quality # build + bundle budget + Chromium/Firefox/WebKit quality suite
make validate-mission-pack # validate dist/demo_pack.zip against the mission pack JSON Schema
make verify-mission-pack-replay # replay-check dist/demo_pack.zip and write dist/mission-pack-replay.json
make backup-restore-drill # prove SQLite and mission-pack restore paths on an isolated mission
make benchmark # deterministic coordination benchmark against scratchpad/message-passing baselines
make examples # execute API and MCP examples and write JSON artifacts
make release-gate  # audit + check + build + migration + e2e + frontend-quality + artifact freshness + demo + schema/replay + backup/restore + benchmark + examples + Docker
make evidence # writes dist/release-evidence.json from current artifacts
make postgres-smoke # Postgres migration + row-lock integration smoke
make fresh-clone-smoke # clean clone with isolated cache/home running check + demo
```

Current quality bar:

- backend tests: 121 passing
- MCP tests: 17 passing
- Playwright E2E: 28 passing
- Frontend quality: 3 cross-browser projects passing
- full backend mypy: passing
- frontend typecheck/lint/build: passing
- backend/frontend/MCP dependency audits: passing
- repo hygiene scan: passing
- release artifact freshness: passing
- performance profile: passing
- Docker image scan: passing
- Docker runtime smoke: passing

Frontier claim boundary:

- Current strict autonomous repo score: 95/100 after the May 23, 2026 UI-state, sample-fixture, and reproduction hardening pass.
- The repo is intentionally not claiming "frontier-grade" or "formally correct" yet. See [docs/FRONTIER_RUBRIC.md](docs/FRONTIER_RUBRIC.md) and [docs/QUALITY_BURN_DOWN.md](docs/QUALITY_BURN_DOWN.md) for the harsher bar and remaining burn-down.

## Production Mode

Local mode is unauthenticated. Production mode requires bearer auth.

```bash
export BATON_ENV=production
export BATON_API_KEY="$(openssl rand -hex 32)"
export BATON_CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
make dev
```

Scoped team tokens are supported:

```bash
export BATON_ENV=production
export BATON_API_KEYS="read-token:reader,ops-token:operator,admin-token:admin"
```

Roles:

- `reader`: read HTTP routes, WebSocket subscription, metrics
- `operator`: reader plus mutating mission operations
- `admin`: operator plus mission import and admin-compatible access

`BATON_API_KEY` remains a compatibility shortcut and is treated as `admin`.

Frontend production auth is intentionally explicit. Only expose `NEXT_PUBLIC_BATON_API_KEY` in trusted internal deployments:

```bash
NEXT_PUBLIC_API_URL=http://localhost:8787 \
NEXT_PUBLIC_WS_URL=ws://localhost:8787 \
NEXT_PUBLIC_BATON_API_KEY="$BATON_API_KEY" \
pnpm --dir frontend build
```

## Docker

Create a `.env` from [.env.example](.env.example), set a real token, then run:

```bash
docker compose up --build
```

Services:

- frontend: [http://localhost:3000](http://localhost:3000)
- backend: [http://localhost:8787](http://localhost:8787)
- readiness: [http://localhost:8787/ready](http://localhost:8787/ready)

The default compose file uses a named Docker volume for SQLite at `/data/baton.sqlite`. To verify the Postgres path locally:

```bash
make postgres-smoke
```

For a Postgres-backed deployment, run the Compose profile, set `BATON_DATABASE_URL` to an async SQLAlchemy URL such as `postgresql+asyncpg://baton:baton@postgres:5432/baton`, and run Alembic before serving:

```bash
cd backend
BATON_DATABASE_URL=postgresql+asyncpg://baton:baton@postgres:5432/baton uv run alembic upgrade head
```

Production mode refuses to auto-create tables. `BATON_ENVIRONMENT=production` starts only when the database is already at the current Alembic head.

## Operations

Backend health surfaces:

- `GET /health`: mode and high-level readiness
- `GET /ready`: database/auth readiness, returns `503` when not ready
- `GET /metrics`: Prometheus-style runtime counters, request duration totals, and span duration totals

Production responses include:

- `x-request-id`
- `x-trace-id`
- `traceparent`
- `x-content-type-options: nosniff`
- `referrer-policy: no-referrer`
- `x-frame-options: DENY`
- HSTS in production

Mission packs are zip files containing exactly one `mission_pack.json` with `schema_version: 1`. Import validates zip shape, uncompressed size, nested payload shape, duplicate mission IDs, schema version, event types, and event payload schemas before writing. Exported packs are validated against the versioned JSON Schema in [backend/baton_substrate/contracts/mission_pack.schema.json](backend/baton_substrate/contracts/mission_pack.schema.json), with public contract history in [docs/SCHEMA_CHANGELOG.md](docs/SCHEMA_CHANGELOG.md).

Mission packs are also replay-checked. `make verify-mission-pack-replay` verifies deterministic event ordering, mission status replay, patch/entity consistency, event-time causal invalidation, energy balance replay, and baton holder replay, writing `dist/mission-pack-replay.json`. See [docs/REPLAY_INVARIANTS.md](docs/REPLAY_INVARIANTS.md).

Operational recovery is executable. `make backup-restore-drill` creates an isolated SQLite mission, exports a mission pack, restores both a raw SQLite backup and the mission pack into fresh databases, and writes a hash/count report under `dist/backup-restore-drill/`. See [docs/OPERATIONS_RUNBOOK.md](docs/OPERATIONS_RUNBOOK.md).

Benchmarking is deliberately scoped. `make benchmark` compares Baton Studio against scratchpad and message-passing baselines on deterministic symbolic coordination tasks, including adversarial negative controls, and writes JSON/Markdown reports under `dist/`. It is not independent validation or proof of real-team lift; see [docs/BENCHMARKS.md](docs/BENCHMARKS.md).

Examples are executable. `make examples` runs API examples against an isolated in-process app and MCP examples against deterministic tool-call mocks, writing artifacts under `dist/examples/`. See [docs/EXAMPLES.md](docs/EXAMPLES.md).

Public repo hygiene is executable. `make repo-hygiene` scans tracked files for high-signal secrets, broken local Markdown links, and non-allowlisted GitHub Actions refs, writing `dist/repo-hygiene.json`. See [docs/REPO_HYGIENE.md](docs/REPO_HYGIENE.md).

Performance profiling is executable. `make performance-profile` writes frontend bundle budgets and in-process backend API timing data to `dist/performance-profile.json`. See [docs/PERFORMANCE_PROFILE.md](docs/PERFORMANCE_PROFILE.md).

Independent reproduction is documented in [docs/REPRODUCTION.md](docs/REPRODUCTION.md). Local and production SLO targets are documented in [docs/SLO_TARGETS.md](docs/SLO_TARGETS.md).

Docker image verification is executable. `docker compose build && make docker-image-scan && make docker-smoke` scans built backend/frontend images for high and critical known CVEs, then runs random-port backend readiness and frontend deep-link smoke checks. See [docs/DOCKER_IMAGE_SCAN.md](docs/DOCKER_IMAGE_SCAN.md).

## Architecture

![Architecture](assets/diagrams/architecture.svg)

### Write Protocol

![Write Protocol](assets/diagrams/write-protocol.svg)

### Baton Arbitration

![Baton Arbitration](assets/diagrams/baton-arbitration.svg)

### Data Model

![Data Model](assets/diagrams/data-model.svg)

Detailed specs:

- [PRODUCT.md](PRODUCT.md)
- [DESIGN.md](DESIGN.md)
- [CITATION.cff](CITATION.cff)
- [docs/FRONTIER_RUBRIC.md](docs/FRONTIER_RUBRIC.md)
- [docs/QUALITY_BURN_DOWN.md](docs/QUALITY_BURN_DOWN.md)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/API_SPEC.md](docs/API_SPEC.md)
- [docs/DATA_MODEL.md](docs/DATA_MODEL.md)
- [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md)
- [docs/DOCKER_IMAGE_SCAN.md](docs/DOCKER_IMAGE_SCAN.md)
- [docs/MCP_SPEC.md](docs/MCP_SPEC.md)
- [docs/PERFORMANCE_PROFILE.md](docs/PERFORMANCE_PROFILE.md)
- [docs/RELEASE_EVIDENCE.md](docs/RELEASE_EVIDENCE.md)
- [docs/REPRODUCTION.md](docs/REPRODUCTION.md)
- [docs/REPO_HYGIENE.md](docs/REPO_HYGIENE.md)
- [docs/REPLAY_INVARIANTS.md](docs/REPLAY_INVARIANTS.md)
- [docs/SLO_TARGETS.md](docs/SLO_TARGETS.md)
- [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md)
- [docs/UX_SPEC.md](docs/UX_SPEC.md)
- [docs/ACCEPTANCE_CHECKLIST.md](docs/ACCEPTANCE_CHECKLIST.md)

## MCP Integration

Start the backend first, then register the MCP server from another project:

```bash
claude mcp add baton-studio -- \
  uv run --project /absolute/path/to/baton-studio/mcp_server \
  baton-mcp-server
```

Production/authenticated backend:

```bash
BATON_BACKEND_URL=http://localhost:8787 \
BATON_API_KEY="$BATON_API_KEY" \
claude mcp add baton-studio -- \
  uv run --project /absolute/path/to/baton-studio/mcp_server \
  baton-mcp-server
```

MCP tools are documented in [docs/MCP_SPEC.md](docs/MCP_SPEC.md) and implemented in [mcp_server/main.py](mcp_server/main.py).

## Repo Layout

```text
backend/        FastAPI substrate server, migrations, simulator, services, pytest suite
frontend/       Next.js control-room app, typed API client, Playwright suite
mcp_server/     Stdio MCP bridge that proxies to the backend HTTP API
assets/         Brand assets, diagrams, generated UI screenshots
docs/           Product, architecture, API, UX, MCP, troubleshooting, acceptance docs
fixtures/       Public sample-mission expectations and deterministic fixture metadata
scripts/        Repo utilities such as diagram rendering
```

## Regenerating Artifacts

```bash
./scripts/render_diagrams.sh
make e2e
```

## Development Notes

- Backend tests live in [backend/tests](backend/tests).
- Frontend E2E tests live in [frontend/tests](frontend/tests).
- MCP tests live in [mcp_server/tests](mcp_server/tests).
- Public security policy lives in [SECURITY.md](SECURITY.md).
- The quality burn-down lives in [docs/QUALITY_BURN_DOWN.md](docs/QUALITY_BURN_DOWN.md).

For contribution workflow and common issues, see [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).
