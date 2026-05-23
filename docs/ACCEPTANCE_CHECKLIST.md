# Acceptance Checklist

This checklist is the practical definition of done for the current local-first release. It is deliberately separate from the harsher frontier rubric in [FRONTIER_RUBRIC.md](FRONTIER_RUBRIC.md).

## Product Acceptance

- [x] First run loads a demo mission in one click.
- [x] Demo mission load shows baton state and agent activity.
- [x] Mission Control summarizes status, energy, baton, recent events, and next actions.
- [x] World Model view shows typed entities and version history.
- [x] Causal Graph view shows nodes, edges, lenses, search, and inspector context.
- [x] Timeline view shows events and paused/resumed/scrubbed replay controls.
- [x] Export Mission Pack produces a zip that can be re-imported.
- [x] Stale frontend mission state recovers after a backend reset.
- [x] Mobile layout avoids horizontal overflow in the covered E2E viewport.

## Engineering Acceptance

- [x] `make dev` is the documented local startup path.
- [x] `make check` covers backend lint/format/typecheck/tests, frontend audit/lint/typecheck, and MCP tests.
- [x] `make audit` covers backend, frontend, and MCP dependency audits.
- [x] `make repo-hygiene` covers high-signal tracked-file secrets, local Markdown links, and GitHub Actions refs.
- [x] `make release-artifacts` covers diagram freshness and screenshot integrity; local runs also catch PNG drift.
- [x] `make performance-profile` covers frontend bundle size and in-process backend API timing budgets.
- [x] `docker compose build && make docker-image-scan` covers high/critical known-CVE scans for built app images.
- [x] `make docker-smoke` covers random-port runtime smoke for built backend/frontend images.
- [x] `make e2e` self-starts the browser suite and refreshes screenshots under `assets/ui/`.
- [x] `make demo` generates `dist/demo_pack.zip` and runs a production frontend build.
- [x] `make release-gate` runs the full local release sequence.
- [x] `make postgres-smoke` verifies the Postgres migration and row-lock path.
- [x] Production startup refuses to create tables and requires the current Alembic head.
- [x] Exported demo mission packs are validated against the public JSON Schema.
- [x] Exported demo mission packs pass deterministic replay and invariant verification.
- [x] `make backup-restore-drill` proves SQLite backup and mission-pack restore paths.
- [x] Deterministic coordination benchmark compares Baton Studio against scratchpad and message-passing baselines.
- [x] Deterministic sample-mission expectations assert known demo world, graph, and event state.
- [x] API and MCP examples execute in CI and emit JSON artifacts.

## Integration Acceptance

- [x] Claude Code can add the MCP server over stdio.
- [x] `baton.health` reports backend status.
- [x] `baton.read_world` returns a mission world snapshot.
- [x] Agents can propose and commit through baton arbitration.
- [x] MCP calls forward production API auth when configured.

## UX Polish Acceptance

- [x] Baton ownership, queue, and energy state are visible in the HUD.
- [x] Timeline event types have distinct state styling.
- [x] Empty states provide a direct next action.
- [x] Empty, loading, error, offline backend, stale mission, unauthorized production, graph search/lenses/counts, route-scoped inspectors, timeline replay, export flow, mobile overflow, and stale mission recovery have Playwright coverage.

## Not Yet Frontier Acceptance

- [x] Concurrent baton contention is stress-tested for the HTTP local-mode path.
- [x] Concurrent commit idempotency is stress-tested for the HTTP local-mode path.
- [x] Concurrent energy spend cannot drive negative balances under HTTP local-mode stress.
- [x] Event taxonomy is generated from one source of truth.
- [x] MCP has full tool-by-tool contract coverage.
- [x] Cross-browser visual verification is deterministic.
- [x] Accessibility and frontend performance budgets are enforced in CI.
- [x] Release evidence manifest records commit, tool versions, artifact hashes, and gate output.
- [x] Mission pack `schema_version` has a public changelog.
- [x] Backup/restore drill emits a machine-readable report artifact.
- [x] Benchmark reports are generated as JSON and Markdown artifacts.
- [x] Example reports are generated for API and MCP execution paths.
- [x] Mission-pack replay verification emits a machine-readable report artifact.
- [x] Repo hygiene emits a machine-readable report artifact.
- [x] Performance profiling emits a machine-readable report artifact.
- [x] Docker image scanning emits a machine-readable report artifact.
- [x] Docker runtime smoke emits a machine-readable report artifact.
- [x] Public design-system, SLO, citation, and independent reproduction docs exist.
