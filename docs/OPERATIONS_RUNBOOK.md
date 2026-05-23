# Operations Runbook

This runbook covers local-first operation and the production-mode boundaries Baton Studio can honestly claim today.

## Backup And Restore Drill

Run:

```bash
make backup-restore-drill
```

The drill writes `dist/backup-restore-drill/backup-restore-report.json` and proves two restore paths from an isolated SQLite mission:

- raw SQLite file backup restored into a fresh database
- exported mission pack restored into a fresh database

The report includes artifact paths, SHA-256 hashes, row-count comparisons, and a claim boundary. Passing the drill means the local backup mechanics are executable. It is not a substitute for managed database backups, off-machine retention, or disaster-recovery testing in a deployed environment.

## Migration Failure

Production mode refuses to start unless the database is at the current Alembic head. Recovery path:

1. Stop the application.
2. Back up the database file or managed database snapshot.
3. Run `cd backend && uv run alembic upgrade head`.
4. Start with `BATON_ENVIRONMENT=production`.
5. Confirm `/ready` returns `200`.

## Corrupted Mission Pack

Mission pack import rejects malformed zip files, oversized payloads, unsupported schema versions, malformed nested objects, duplicate mission IDs, and invalid event payloads. Recovery path:

1. Keep the rejected pack as evidence.
2. Run `make validate-mission-pack` against a known-good generated pack to separate environment failure from pack failure.
3. Inspect the API `detail` message for the first rejected field.
4. Re-export from the source mission if available.

## Auth Lockout

Production auth is configured through `BATON_API_KEY` or scoped `BATON_API_KEYS`.

Recovery path:

1. Rotate to a new `admin` token in the runtime secret store.
2. Restart the service.
3. Check `/ready` with the new token.
4. Revoke leaked or stale tokens in the deployment layer.

## Observability Correlation

Every HTTP response includes `x-request-id`, `x-trace-id`, and `traceparent`. Clients may send `traceparent` to join Baton Studio requests to an upstream trace. `/metrics` exposes request counters, request duration totals, span counters, span duration totals, retained request sample count, and retained span sample count.

Use `x-request-id` for support tickets and user-visible incident notes. Use `x-trace-id` when correlating HTTP, service, event, and DB activity across logs and metrics.

## CI Drift

If GitHub CI fails while local gates pass:

1. Compare the failing job to `make release-gate`.
2. Check toolchain versions in the release evidence manifest.
3. Re-run the failed workflow once if the failure is a network checkout or package registry transient.
4. Treat repeat failures as product issues, not CI noise.
