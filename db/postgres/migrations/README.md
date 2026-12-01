# PostgreSQL migration artifacts

This directory is the live home for reviewed PostgreSQL DDL that targets the
Azure PostgreSQL flexible-server databases used by the Python persistence
migration path.

These files are intentionally outside `Fabric.Data/Migrations`: that directory
is scanned by the SQL Server migration runner, and PostgreSQL syntax must never
be executed there. `Infrastructure/migration-runner/migration_runner.py`
explicitly excludes this directory from SQL Server bulk execution.

Each SQL file here is the dialect-specific mirror for the same-named live
Python migration under `build-stage-edge/korenet_infrastructure/persistence/migrations/`.
Keep both sides in sync when either changes.
