# Replay Invariants

Baton Studio mission packs are not just archives. They are replayable evidence bundles for a mission's world state, event timeline, causal graph, baton state, patches, and energy balances.

## Gate

```bash
make demo
make validate-mission-pack
make verify-mission-pack-replay
```

`make verify-mission-pack-replay` reads `dist/demo_pack.zip`, verifies deterministic replay invariants, and writes `dist/mission-pack-replay.json`.

The report includes:

- mission ID and schema version
- event, patch, entity, causal, and energy counts
- deterministic replay digest
- failure list
- explicit claim boundary

## What It Proves

The verifier checks:

- Mission-pack shape matches the versioned JSON Schema.
- Every event payload matches the versioned event taxonomy.
- Events are sorted by `(ts, event_id)` for deterministic cursor/replay behavior.
- Mission status can be replayed from `mission.created` and `mission.status_changed`.
- Entity versions are contiguous from version `1` and deleted entities end with deletion provenance.
- Committed patches have proposal and commit events, and committed entity versions exist in the exported version table.
- Causal edges reference existing nodes and have matching `causal.edge_added` events.
- Causal invalidations replay against the graph as it existed at that event, not against the final graph.
- Stale causal nodes have `causal.invalidated` provenance.
- Energy allocation, rebalance, and spend events replay to the exported final balances.
- Baton events replay to the exported final holder when baton events exist.

## What It Does Not Prove

This is local deterministic verification. It is not independent review, live-agent evaluation, or a formal proof of distributed correctness. It is designed to catch contract drift, corrupted packs, and semantic inconsistencies before public release.
