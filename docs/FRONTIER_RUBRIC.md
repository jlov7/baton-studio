# Frontier Rubric

This rubric is intentionally harsher than a normal OSS release checklist. It asks whether Baton Studio would survive review from a frontier AI lab researcher or infrastructure engineer who is looking for weak assumptions, not reasons to be impressed.

The target is not "nice demo." The target is a credible agent coordination substrate: clear semantics, adversarial tests, reproducible evidence, explicit trust boundaries, and an interface that helps expert operators reason faster.

## What 100/100 Means

A true 100/100 system has all of these properties at once:

- A fresh clone can reproduce every claimed gate with one command.
- Main has no known high or moderate dependency vulnerabilities across backend, frontend, MCP, Docker, and CI actions.
- CI is green on the pushed commit, not merely green locally.
- The core invariants are specified, tested, and enforced at the lowest practical layer: baton ownership, single-writer commits, energy non-negativity, event ordering, import/export schema validity, and causal invalidation semantics.
- Concurrency behavior is proven by stress tests against SQLite local mode and at least one Postgres-compatible mode.
- The event taxonomy is versioned and generated from one source of truth, with backend, frontend, MCP, and docs in agreement.
- Mission packs are deterministic, bounded, schema-versioned, round-trip tested, and safe against malformed archives.
- Production mode has explicit auth, CORS, rate limiting, security headers, request IDs, structured logs, readiness, metrics, and documented operational failure modes.
- MCP is treated as a product surface: tool schemas, auth forwarding, structured errors, non-200 backend handling, and contract tests for every tool.
- The UI is not a template: it is an operational instrument with durable mission state, inspectable world objects, graph lenses, replay, empty/error/loading states, mobile usability, and deterministic visual verification.
- Documentation is honest enough that a skeptical evaluator can identify both the strengths and the remaining limits without asking the maintainer.
- There is a research-grade evaluation harness showing when baton/world/causal/energy coordination improves agent work compared with plausible baselines.

## Automatic Score Caps

These caps prevent flattering scores when a single class of issue should dominate the judgement.

| Condition | Maximum Score |
| --- | ---: |
| Known exploitable dependency vulnerability in a runtime path | 55 |
| Red main CI or unreproducible release gate | 65 |
| Open dependency/security PRs that are not merged or deliberately rejected with evidence | 70 |
| No adversarial tests for core invariants | 78 |
| No concurrency stress evidence for baton, commit, and energy flows | 80 |
| UI lacks deterministic browser/visual/a11y evidence | 82 |
| Production mode lacks explicit trust-boundary docs | 84 |
| No product/research evaluation harness | 88 |
| No independent external review or reproduction | Public acclaim confidence cap: 92 |

The last cap is not a blocker for autonomous engineering work. It is a blocker for claiming independent critical acclaim before anyone independent has reproduced or reviewed it.

## Scoring Matrix

| Area | Weight | 100/100 Standard | Current Harsh Judgement |
| --- | ---: | --- | --- |
| Product thesis and wedge | 10 | A technically serious buyer understands the pain, the differentiator, and why local-first is a strength within one minute. | Strong concept and good docs, but still needs a benchmark showing advantage over baseline agent workflows. |
| Frontend operator UX | 12 | Mission, World, Graph, Timeline, Export, and inspector flows are dense, readable, responsive, stateful, accessible, and visually distinctive without ornament. | Strong control-room direction with E2E coverage; needs cross-browser visual budget, a11y scan, keyboard completeness, and perf budgets. |
| Substrate semantics | 14 | Event taxonomy, world model, causal invalidation, baton, energy, replay, and import/export schemas are versioned contracts with property tests. | Useful implementation exists; contracts still need a single generated source of truth and deeper adversarial tests. |
| Backend correctness and concurrency | 14 | Atomic baton/commit/energy behavior is stress-tested under contention and does not depend on optimistic assumptions. | Row-locking semantics are used where supported; SQLite local mode and commit/energy races need explicit stress evidence. |
| Security and trust boundaries | 12 | Auth, CORS, request IDs, headers, upload bounds, zip validation, rate limits, token hygiene, threat model, and dependency audits are continuously verified. | Dependency audits and baseline production auth are in place; rate limiting, token rotation guidance, and query-token leakage mitigation remain. |
| MCP product surface | 8 | Every tool has schema tests, auth tests, structured error tests, backend failure tests, and examples that work from a fresh clone. | Smoke and several contract tests exist; full matrix coverage remains. |
| Verification and reproducibility | 14 | One release gate proves lint, typecheck, unit tests, contract tests, audits, E2E, screenshots, demo pack, migrations, Docker, and artifact freshness. | Gates exist, but the repo needs one canonical release gate and a current evidence manifest. |
| Operations and deployment | 8 | Docker, readiness, metrics, migration flow, backups, restore drill, Postgres path, log shape, and failure-mode docs are tested. | Docker and health surfaces exist; restore drill, Postgres smoke, and migration-only production discipline remain. |
| Documentation and public repo hygiene | 8 | README, architecture, API, MCP, UX, data model, security policy, contribution flow, and claim boundaries are precise and current. | Good public docs; previous burn-down overclaimed completion and needed this stricter rubric. |

## Current Score

Current strict autonomous repo score after the concurrency and evidence pass is **78/100**. The remaining cap is driven by missing event payload schemas, Postgres-compatible concurrency evidence, broader WebSocket tests, cross-browser visual verification, and a real research evaluation harness.

That score is deliberately lower than a normal product-readiness score. Baton Studio is a strong local-first product prototype, but frontier-grade scrutiny requires stronger concurrency, adversarial, reproducibility, performance, and evaluation evidence.

## The Path From 78 To 100

The score does not rise through prose. It rises only when a blocker has:

1. A code or documentation change.
2. A regression test or deterministic verification gate.
3. Evidence from the current commit.
4. A public claim boundary that says what is and is not proven.

Use [QUALITY_BURN_DOWN.md](QUALITY_BURN_DOWN.md) as the implementation ledger.
