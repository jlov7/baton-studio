# Executable Examples

Baton Studio keeps public examples executable so API and MCP docs do not drift from the implementation.

Run:

```bash
make examples
```

Outputs:

- `dist/examples/api-examples.json`
- `dist/examples/mcp-examples.json`

The API examples run against an isolated in-process FastAPI app backed by SQLite. They cover health, demo creation, mission reads, agent reads, world reads, patch reads, causal graph reads, event pagination, and mission-pack export.

The MCP examples execute real MCP tool handlers against a deterministic backend mock. They cover health, event taxonomy, world reads, type listing, baton claim, and energy balance.

Claim boundary: these examples prove request/response shape and documented execution paths. They are not load tests, external integration tests, or independent reproduction evidence.
