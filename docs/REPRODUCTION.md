# Independent Reproduction

This guide is for evaluators starting without maintainer context.

## Fresh Clone

```bash
git clone https://github.com/jlov7/baton-studio.git
cd baton-studio
make fresh-clone-smoke
```

The smoke clones the current repo into an isolated temp directory, uses isolated caches, and runs the documented check/demo path.

## Full Local Gate

```bash
make release-gate
make evidence
shasum -a 256 -c dist/release-evidence.sha256
```

Expected result: every gate exits 0 and `dist/release-evidence.json` matches the checksum file.

## UI Verification

```bash
make e2e
make frontend-quality
make release-artifacts
```

These commands cover mission persistence, empty/loading/error/offline/stale/auth states, graph lenses and no-blank counts, route-scoped inspector history, timeline replay, mobile overflow, cross-browser accessibility, and screenshot/diagram freshness.

## Backend And Data Verification

```bash
make check
make postgres-smoke
make backup-restore-drill
make validate-mission-pack
make verify-mission-pack-replay
```

These commands cover type/lint/test gates, Postgres migration and baton row-lock smoke, SQLite and mission-pack restore, JSON Schema validation, and deterministic replay invariants.

## Research Harness

```bash
make benchmark
```

The benchmark is deterministic and symbolic. It includes baseline comparisons and negative controls, but it is not independent live-agent evidence.

## Claim Boundary

Passing this guide proves the repo is reproducible on your machine. It does not prove real-team productivity lift, formal correctness, or independent critical acclaim.
