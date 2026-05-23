# Threat Model

This document records the trust boundaries Baton Studio actually enforces today. It is intentionally conservative.

## Assets

- Mission world state, entity versions, causal graph, event log, baton state, and energy accounts.
- Mission pack archives imported from local or remote users.
- Production API tokens and frontend-exposed internal deployment tokens.
- MCP tool calls that can mutate mission state through the backend.
- Logs, request IDs, metrics, and screenshots generated during verification.

## Trust Boundaries

| Boundary | Local Mode | Production Mode |
| --- | --- | --- |
| HTTP API | Unauthenticated for demo speed | Bearer token required outside public health/docs paths |
| WebSocket | Unauthenticated for demo speed | Reader token required |
| MCP bridge | Proxies to local backend | Forwards `BATON_API_KEY` as bearer auth |
| Mission pack import | Local operator action | Admin token required |
| SQLite data | Local file/process boundary | Acceptable for single-node deployments only |
| Browser frontend | Trusted local/internal operator | Do not expose public internet access with static admin tokens |

## Current Controls

- Production mode requires `BATON_API_KEY` or scoped `BATON_API_KEYS`.
- Roles are `reader`, `operator`, and `admin`; import requires `admin`.
- Production CORS uses configured origins.
- Security headers include `nosniff`, `no-referrer`, `DENY`, and HSTS in production.
- Request IDs and trace IDs are attached to HTTP responses and structured request logs.
- `/metrics` exposes request counters plus bounded span counters/durations for HTTP, selected service calls, event emission, and DB sessions.
- Mission pack import bounds compressed shape, uncompressed size, schema version, duplicate IDs, and nested payload shape.
- WebSocket browser auth uses `Sec-WebSocket-Protocol` token transport to avoid putting tokens in URLs.
- WebSocket `?token=` auth remains as a compatibility fallback and logs `websocket_query_token_used` in production.
- Mutating HTTP flows for baton, commit, and energy spend use an in-process mission write lock to serialize local concurrent requests.

## Known Residual Risks

- Static bearer tokens do not provide rotation, revocation, expiry, or per-user audit identity.
- Query-string WebSocket tokens can leak through proxy or access logs; do not use them for production browser clients.
- `NEXT_PUBLIC_BATON_API_KEY` is visible to anyone with frontend access and is only appropriate for trusted internal deployments.
- SQLite is a single-node local persistence mode. The in-process mission write lock protects concurrent requests inside one backend process, not multiple backend processes.
- Postgres-compatible row-locking behavior needs a dedicated integration smoke path before claiming multi-process production correctness.
- There is no rate limiter yet; deploy behind a trusted reverse proxy for internet-exposed environments.
- Metrics are process-local and not a long-retention audit warehouse.

## Deployment Requirements

For a trusted internal production deployment:

1. Set `BATON_ENV=production`.
2. Use scoped `BATON_API_KEYS`; avoid sharing admin tokens with readers.
3. Set exact `BATON_CORS_ORIGINS`.
4. Terminate TLS before the backend.
5. Strip query strings from proxy access logs.
6. Prefer browser WebSocket subprotocol auth; reserve `?token=` for non-browser clients or local diagnostics.
7. Run Alembic migrations before serving.
8. Keep SQLite to a single backend process, or move to Postgres before horizontal scaling.

## Token Rotation

`BATON_API_KEYS` is the rotation surface today:

1. Add a new token with the same or narrower role: `new-token:operator`.
2. Deploy/restart with both old and new tokens present.
3. Move clients to the new token.
4. Remove the old token from `BATON_API_KEYS`.
5. Deploy/restart again.

Use scoped reader/operator/admin tokens rather than one shared admin token. Treat frontend-exposed tokens as internal-deployment credentials only.

## Abuse Cases

| Abuse Case | Current Outcome | Remaining Work |
| --- | --- | --- |
| Unauthenticated production write | Rejected with `401` | Add rate limiting |
| Reader attempts write | Rejected with `403` | Add token identity audit |
| Oversized mission pack | Rejected before import | Add fuzz/property tests |
| Malformed mission pack | Rejected before import | Add schema-based corpus |
| Concurrent duplicate commit | Serialized by mission write lock in one process | Add Postgres multi-process smoke |
| Concurrent energy overspend | Serialized by mission write lock in one process | Add database-level invariant |
| Browser token in WebSocket URL | Avoided by subprotocol auth | Deprecate query-token fallback later |
| MCP backend offline | Structured MCP error | Add full tool matrix examples |
