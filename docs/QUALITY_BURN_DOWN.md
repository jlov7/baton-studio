# Quality Burn-Down

This is the public hardening ledger for Baton Studio. It is not a victory lap. It separates shipped local-first quality from the remaining work needed before making frontier-grade claims.

For the scoring standard, see [FRONTIER_RUBRIC.md](FRONTIER_RUBRIC.md).

## Current Position

- Strict autonomous repo score: **95/100** after the May 23, 2026 UI-state, sample-fixture, and reproduction hardening pass.
- Local-first product maturity: strong prototype with production hardening.
- Frontier-lab maturity: not yet. The remaining gaps are mostly live-agent or independent evaluation beyond the deterministic harness, plus deployed-environment operational proof.
- Claim boundary: do not claim "world-class", "frontier-grade", "Karpathy-level", or "formally correct" in public copy until the P0 and P1 lists below are closed with evidence.

## Closed In This Pass

- [x] Cleared the current Python dependency audit blocker by upgrading backend `fastapi` and transitive `starlette`.
- [x] Cleared the MCP dependency audit blocker by upgrading `mcp`, `sse-starlette`, and transitive `starlette`.
- [x] Merged the safe frontend Dependabot updates into the lockfile: `@playwright/test`, `@types/node`, `@types/react`, `framer-motion`, and `postcss`.
- [x] Updated the frontend PostCSS override so the lockfile and workspace policy agree.
- [x] Updated CI's pnpm version to match the current locked toolchain.
- [x] Added this harsher rubric so known vulnerabilities, red CI, and missing adversarial evidence cap the score.
- [x] Added and passed `make release-gate`: audits, checks, production build, fresh migration, E2E, demo pack, Docker config, and Docker build.
- [x] Pushed the hardened baseline to `main` and confirmed GitHub CI passed.
- [x] Closed the superseded Dependabot PRs after their updates landed in the main dependency baseline.
- [x] Added a per-run release evidence manifest with test counts, tool versions, hashes, and Docker image evidence.
- [x] Added in-process mission write locks for local-mode baton, commit, and energy mutations.
- [x] Added HTTP concurrency regressions for baton contention, duplicate commit, and energy overspend.
- [x] Moved browser WebSocket auth off query strings and onto `Sec-WebSocket-Protocol` token transport.
- [x] Added a threat model with deployment guidance, SQLite concurrency limits, and token rotation guidance.
- [x] Expanded MCP contract tests across every tool schema and backend error shape.
- [x] Added a versioned event taxonomy contract consumed by backend validation, frontend timeline rendering, MCP, and docs.
- [x] Added event payload schema tests and mission-pack import rejection for malformed event payloads.
- [x] Added rich import/export round-trip coverage for large event logs, deleted entities, causal edges, energy accounts, and rejected patches.
- [x] Added deterministic parser boundary fuzz tests for mission packs.
- [x] Added WebSocket tests for auth, stale mission rejection, disconnect cleanup, cursor replay, and slow consumer removal.
- [x] Added and passed `make postgres-smoke`, which runs Alembic against Postgres and proves row-lock baton contention semantics.
- [x] Added and passed `make fresh-clone-smoke` for isolated clone reproducibility.
- [x] Added and passed `make frontend-quality`: production build, bundle budget, axe checks, keyboard/control checks, graph/timeline alternatives, and Chromium/Firefox/WebKit visual/render assertions.
- [x] Enforced migration-only production startup: `BATON_ENVIRONMENT=production` now verifies Alembic head and refuses ORM `create_all`.
- [x] Added a versioned mission pack JSON Schema, schema changelog, and `make validate-mission-pack` release gate check for exported demo packs.
- [x] Added `make benchmark`: deterministic symbolic coordination benchmark, baseline comparison, negative control, JSON output, and Markdown report.
- [x] Added `make backup-restore-drill`: isolated SQLite mission creation, raw DB backup restore, mission-pack restore, count comparison, hashes, and report artifact.
- [x] Added `make examples`: API examples against an isolated app and MCP examples against deterministic tool-call mocks.
- [x] Added `make verify-mission-pack-replay`: deterministic mission-pack replay and invariant verification with a JSON report artifact.
- [x] Added `make repo-hygiene`: tracked-file secret scan, local Markdown link checker, GitHub Actions allowlist policy, and JSON report artifact.
- [x] Added `make performance-profile`: production frontend bundle budget profile and in-process backend API latency profile.
- [x] Added `make release-artifacts`: diagram freshness, screenshot integrity, local PNG drift checks, and CI-safe raster validation.
- [x] Added `make docker-image-scan`: Trivy high/critical known-CVE scan for built backend/frontend images.
- [x] Added `make docker-smoke`: random-port backend readiness and frontend deep-link smoke for built images.
- [x] Added Playwright UI-state coverage for loading, error, offline backend, stale mission, unauthorized production, route-scoped inspector history, graph count probes, mobile keyboard overflow, and timeline replay controls.
- [x] Added public design-system, SLO, citation, and independent reproduction documentation.
- [x] Added executable sample-mission expectations and adversarial negative-control benchmark fixtures.

## Already Shipped

- [x] Control-room frontend around Mission, World, Graph, Timeline, Export, and route-scoped inspection.
- [x] Product and design source-of-truth docs.
- [x] Typed SQLAlchemy 2.0 ORM models.
- [x] Alembic migration support.
- [x] Foreign keys, indexes, uniqueness constraints, and delete provenance for core rows.
- [x] Official public contracts: `POST /demo/start`, `POST /missions/{mission_id}/export`, `POST /missions/import`, `WS /ws/{mission_id}`.
- [x] Mission existence validation on child routes.
- [x] Production mode with bearer auth.
- [x] Scoped production tokens for `reader`, `operator`, and `admin`.
- [x] Configured CORS origins instead of wildcard production CORS.
- [x] Defensive security headers.
- [x] Request IDs and structured request logging.
- [x] `/ready` deploy readiness.
- [x] Prometheus-style `/metrics`.
- [x] Mission pack import validation for malformed zips, oversized uncompressed payloads, duplicate IDs, invalid nested shapes, and unsupported schema versions.
- [x] Mission pack import validation for stable event types and event payload schemas.
- [x] Event cursor ordering for same-timestamp events.
- [x] Energy spend validation and commit energy gates.
- [x] Demo energy rebalancing so balances do not exceed mission budget.
- [x] MCP auth forwarding and structured backend error handling.
- [x] Backend, frontend, and MCP dependency audit commands.
- [x] Dockerfiles, Compose, `.env.example`, and Docker ignore files.
- [x] Frontend stale-mission recovery after backend reset.
- [x] Playwright regressions for mission persistence, graph lenses, timeline replay, export, mobile overflow, and stale mission recovery.
- [x] Public README, API, architecture, data model, MCP, troubleshooting, contribution, issue, PR, and security docs.
- [x] Public GitHub CI and dependency update configuration.

## P0: Blocks Frontier Claims

These are autonomous blockers. They do not require external humans, only engineering work and evidence.

- [x] Run and pass the canonical release gate from the current working tree.
- [x] Push the current dependency fixes and confirm GitHub CI is green on `main`.
- [x] Close or supersede all open Dependabot PRs through the pushed dependency baseline.
- [x] Add a machine-readable release evidence manifest with commit SHA, tool versions, test counts, screenshot hashes, demo pack hash, and Docker image build result.
- [x] Add a CI job that runs the canonical release gate or an equivalent split matrix.
- [x] Add baton contention stress tests with concurrent claim, queue, release, timeout, and stale lease scenarios for the local HTTP path.
- [x] Add commit race tests proving a pending proposal can commit at most once under concurrent requests for the local HTTP path.
- [x] Add energy spend race tests proving balances cannot go negative under concurrent spends for the local HTTP path.
- [x] Add a Postgres-compatible integration smoke path for row-level locking semantics.
- [x] Document SQLite's local-mode concurrency limits honestly and test the expected local behavior.
- [x] Move event taxonomy into a single versioned source of truth consumed by backend, frontend, MCP, and docs.
- [x] Add event payload schema tests for every `mission.*`, `agent.*`, `baton.*`, `patch.*`, `causal.*`, and `energy.*` event.
- [x] Add import/export round-trip tests with large event logs, deleted entities, causal edges, energy accounts, and rejected patches.
- [x] Add property or fuzz tests for mission pack parser boundaries.
- [x] Add WebSocket subscription tests for auth, stale mission, disconnect, cursor resume, and slow consumer behavior.
- [x] Add rate limiting or documented deployment guidance for production mode.
- [x] Remove or mitigate WebSocket query-token leakage risk for production deployments.
- [x] Add token rotation and revocation guidance for scoped API keys.
- [x] Add an explicit threat model covering local demo mode, production mode, MCP proxying, imports, WebSocket subscriptions, and logs.
- [x] Add deterministic visual verification across Chromium, Firefox, and WebKit.
- [x] Add accessibility checks for keyboard navigation, focus traps, color contrast, labels, and graph/timeline alternatives.
- [x] Add frontend performance budgets for bundle size, initial load, graph render, timeline render, and replay interaction.
- [x] Add MCP contract tests for every tool schema, auth failure, backend non-200 response, malformed backend response, and connection failure.
- [x] Add a fresh-clone smoke script that proves README quickstart commands work on an empty machine profile.

## P1: Required For 90+

- [x] Enforce migration-only production startup or make `create_all` impossible in production mode.
- [x] Add a backup and restore drill for SQLite mission data and mission packs.
- [x] Add a Postgres compose profile and migration smoke test.
- [x] Add OpenTelemetry-compatible trace IDs or structured spans around route, service, event, and DB operations.
- [x] Add bounded pagination tests for events, world snapshots, patches, agents, and causal graph queries.
- [x] Add event replay determinism tests from exported mission packs.
- [x] Add causal invalidation tests for branching graphs, repeated invalidations, disconnected nodes, and event-time replay state.
- [x] Add invariant tests for delete provenance and historical version readability after delete.
- [x] Add JSON schema validation for exported mission packs in CI.
- [x] Add a public schema changelog for `mission_pack.schema_version`.
- [x] Add generated API examples that are executed in CI.
- [x] Add generated MCP examples that are executed in CI.
- [x] Add release artifact freshness checks for diagrams and UI screenshots.
- [x] Add UI tests for all empty, loading, error, offline backend, stale mission, and unauthorized production states.
- [x] Add mobile keyboard and small-screen overflow tests beyond the current basic mobile screenshots.
- [x] Add graph no-blank-canvas checks with machine-readable node and edge counts.
- [x] Add route-scoped inspector tests for deep links and browser back/forward behavior.
- [x] Add timeline replay tests for paused, resumed, filtered, and scrubbed states.
- [x] Add design-system documentation for tokens, state colors, spacing, motion, and component states.
- [x] Add a public performance profile with measured numbers and budgets.
- [x] Add Docker image vulnerability scanning.
- [x] Pin or policy-check GitHub Actions dependencies.
- [x] Add secret scanning to the release gate.
- [x] Add docs link checking to the release gate.
- [x] Add a `CITATION.cff` if the project is positioned as a research artifact.

## P2: Required For 100/100

- [x] Build a research evaluation harness comparing Baton Studio workflows against plausible baselines such as prompt-only coordination, linear scratchpad coordination, and message-passing-only coordination.
- [x] Include reproducible sample missions with known expected event graphs and world states.
- [x] Add metrics for conflict reduction, stale-assumption detection, replay usefulness, and coordination overhead.
- [x] Add calibration tasks where Baton Studio should not help, so the evaluation cannot only reward the product's preferred framing.
- [x] Add a benchmark report generator that emits machine-readable JSON and a human-readable summary.
- [x] Add negative-control fixtures for invalid claims, conflicting causal chains, and misleading energy budgets.
- [ ] Add import/export compatibility tests across schema versions once `schema_version > 1` exists.
- [x] Add documented SLO targets for local and production modes.
- [x] Add a maintainer runbook for incident triage, failed migrations, corrupted mission packs, auth lockout, and CI drift.
- [x] Add independent reproduction instructions that do not require maintainer context.

## Current Gates

The current verification surface is good but not yet sufficient for a frontier claim:

- `make check`: backend lint, format check, full mypy, backend tests, frontend audit/lint/typecheck, MCP tests.
- `make audit`: backend, frontend, and MCP dependency vulnerability audit.
- `make repo-hygiene`: high-signal tracked-file secret scan, local Markdown link check, and GitHub Actions allowlist policy.
- `make release-artifacts`: diagram freshness, screenshot integrity, local PNG drift checks, and CI-safe raster validation.
- `make performance-profile`: frontend bundle budget profile and in-process backend API timing profile.
- `docker compose build && make docker-image-scan`: high/critical known-CVE scan for built backend/frontend images.
- `make docker-smoke`: random-port runtime smoke for built backend/frontend images.
- `pnpm --dir frontend build`: frontend production build.
- Fresh SQLite `alembic upgrade head`.
- `make e2e`: browser E2E and screenshot refresh.
- `make frontend-quality`: production build, bundle budget, axe checks, and Chromium/Firefox/WebKit quality tests.
- `make demo`: demo mission pack and production frontend build.
- `make validate-mission-pack`: JSON Schema and event-taxonomy validation for the generated demo pack.
- `make verify-mission-pack-replay`: deterministic replay and invariant verification for the generated demo pack.
- `make backup-restore-drill`: SQLite file backup and mission-pack restore drill with report artifact.
- `make benchmark`: deterministic symbolic coordination benchmark with JSON and Markdown reports.
- `make examples`: executable API and MCP examples with JSON artifacts.
- `docker compose config`.
- `make postgres-smoke`: Postgres Compose profile, Alembic upgrade, and row-lock baton contention smoke.
- `make fresh-clone-smoke`: isolated clean clone running the documented check/demo path.
- `docker compose build`.

The repo now includes `make release-gate` to run those gates in one sequence.

## Claims Barred Until The Burn-Down Closes

Do not claim:

- "Frontier-grade"
- "Karpathy-level"
- "Formally correct"
- "Production SaaS ready"
- "Proven to improve real agent teams"
- "Independently validated"

Acceptable public framing today:

> Baton Studio is a local-first agent operations room with a hardened demo path, production-mode trust boundaries, MCP integration, and an explicit burn-down toward frontier-grade correctness and evaluation.
