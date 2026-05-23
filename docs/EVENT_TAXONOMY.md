# Event Taxonomy

The versioned source of truth is [event_taxonomy.json](../backend/baton_substrate/contracts/event_taxonomy.json).

It defines:

- stable event names
- event domains
- display labels
- timeline UI state
- JSON Schema payload contracts
- valid example payloads used by tests

The contract is consumed by:

- backend event emission and mission-pack import validation
- frontend timeline labels and event styling through a generated mirror checked by `scripts/check_event_taxonomy_sync.py`
- MCP `baton.event_taxonomy`
- API and data-model documentation

Current stable domains are `mission.*`, `agent.*`, `baton.*`, `patch.*`, `causal.*`, and `energy.*`.

Validation gates:

```bash
cd backend
uv run pytest -q tests/test_event_taxonomy.py tests/test_backend_hardening.py

cd ../mcp_server
uv run pytest -q

cd ..
python3 scripts/check_event_taxonomy_sync.py
```
