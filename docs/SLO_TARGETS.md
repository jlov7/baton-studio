# SLO Targets

These are engineering targets for operating Baton Studio. They are not public SaaS guarantees until measured in a deployed environment with representative users.

## Local-First Mode

| Surface | Target |
| --- | ---: |
| `make dev` to usable Mission Control | < 60 s on a normal developer machine |
| `POST /demo/start` | p95 < 6 s |
| Core read APIs | p95 < 200 ms |
| Mission export | p95 < 300 ms for the demo pack |
| Frontend initial JS gzip | < 1.1 MB |
| Largest JS gzip chunk | < 350 KB |
| Mission pack import size | Bounded by `BATON_MAX_MISSION_PACK_BYTES` |

`make performance-profile` verifies the local API and bundle budgets on the current machine/CI class.

## Production Mode

| Surface | Target |
| --- | ---: |
| Readiness endpoint correctness | 100% of deploy checks |
| Authenticated read APIs | p95 < 300 ms before external network latency |
| Mutating mission APIs | p95 < 500 ms before external network latency |
| WebSocket reconnect after transient disconnect | < 5 s client-side retry window |
| Known high/critical image CVEs | 0 at release gate |
| Dependency vulnerabilities at moderate or above | 0 unless explicitly documented as dev-only |
| Recovery point for SQLite local deployments | Last successful filesystem backup or mission-pack export |

Production SLOs require deployment-specific load tests, log retention, backup cadence, and incident ownership before they can be treated as customer commitments.

## Error Budgets

The local release gate has no error budget for:

- Red main CI.
- Broken documented quickstart.
- Known high/critical dependency or image vulnerabilities.
- Mission-pack replay failures.
- Failed backup/restore drill.
- Failed auth/CORS/readiness checks in production mode.
