# Performance Profile

`make performance-profile` writes `dist/performance-profile.json`.

The profile is intentionally deterministic and local. It measures:

- frontend JavaScript bundle size from the production Next.js build
- largest JavaScript chunk size
- `POST /demo/start` wall-clock time against an isolated in-process backend app
- median, p95, min, max, status codes, and response sizes for core API reads
- mission export latency against the same isolated in-process backend app

Current local budgets:

| Surface | Budget |
| --- | ---: |
| Total raw JS | 3.5 MB |
| Total gzip JS | 1.1 MB |
| Largest gzip JS chunk | 350 KB |
| `GET /health` p95 | 50 ms |
| Mission/agent reads p95 | 100 ms |
| World/graph reads p95 | 200 ms |
| Events read p95 | 150 ms |
| Mission export p95 | 300 ms |
| Demo start max | 6,000 ms |

This profile is a smoke gate, not a production load test. It proves the local demo path and core read APIs stay inside explicit budgets on the current machine/CI class. Production SLO targets are documented in [SLO_TARGETS.md](SLO_TARGETS.md), but they still need deployed-environment load testing before any public SaaS claim.
