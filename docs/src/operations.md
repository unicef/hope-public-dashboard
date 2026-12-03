# Operations

## Aggregate synchronization

Aggregate data is synchronized every **3 hours** by the `Sync daily aggregates`
periodic task (`hope_dashboard.analysis.tasks.schedule_sync_daily_aggregates`).
The task is installed or updated when `django-admin upgrade` runs.

The public aggregates API is cached for **3 hours** as well. Each successful
synchronization invalidates the cached responses, so dashboards normally see new
data immediately after a sync instead of waiting for the cache to expire.

Synchronizations are guarded by a non-blocking cache lock: if a previous run is
still in progress when the next one starts, the new run is skipped and its job is
marked `SKIPPED` with a "previous synchronization is still running" message.

## Releasing

The project uses explicit semantic versions in `pyproject.toml`:

1. Bump `version` in `pyproject.toml`.
2. Commit as `Bump version to X.Y.Z`.
3. Tag the release as `vX.Y.Z`.

The release and Docker workflows verify that the tag matches the project
version before building or publishing.
