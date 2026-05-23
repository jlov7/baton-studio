# Schema Changelog

This file records public data contract changes for mission packs. The current mission pack JSON Schema lives at `backend/baton_substrate/contracts/mission_pack.schema.json`, and the release gate validates `dist/demo_pack.zip` against it.

## Mission Pack `schema_version: 1`

Initial public schema for exported Baton Studio mission packs.

Required top-level sections:

- `mission`
- `entity_types`
- `entities`
- `baton_state`
- `agents`
- `entity_versions`
- `patches`
- `causal_nodes`
- `causal_edges`
- `energy_accounts`
- `events`

Compatibility promise:

- Readers may reject unknown `schema_version` values.
- Exporters must include every required top-level section, even when a section is empty.
- Event payloads must satisfy the versioned event taxonomy in `backend/baton_substrate/contracts/event_taxonomy.json`.
- Future schema versions must add a new changelog entry and compatibility test before release.
