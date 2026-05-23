# Benchmarks

Baton Studio now includes a deterministic coordination benchmark harness. It is intentionally modest and explicit about its limits.

Run it with:

```bash
make benchmark
```

Outputs:

- `dist/coordination-benchmark.json`
- `dist/coordination-benchmark.md`

Current benchmark fixture:

- `benchmarks/coordination/tasks.json`

Protocols compared:

- `scratchpad`
- `message_passing`
- `baton_substrate`

Metrics:

- conflict reduction
- stale-assumption detection
- replay usefulness
- coordination efficiency
- negative-control delta

Claim boundary:

This is a deterministic symbolic benchmark. It is not independent validation, not a live-agent study, and not proof that Baton Studio improves real teams. Its purpose is to make the evaluation surface executable, inspectable, and hard to hand-wave.
