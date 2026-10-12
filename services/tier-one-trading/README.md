# Tier One Workspace SQL Server Persistence

This service stores operator workspace records, not executed payments or orders.
The SQL adapter uses pyodbc and Microsoft ODBC Driver 18. The container installs
the driver on Debian 12; Windows needs the driver installed separately.

## Configuration and Schema

- `KORENET_SQL_CONNECTION_STRING`: an approved ODBC connection string supplied by
  the existing `korenet-secrets` / `KORENET_SQL_CONNECTION_STRING` secret reference.
  Production must use `Driver={ODBC Driver 18 for SQL Server}`, encrypted TLS with
  certificate validation (`Encrypt=yes;TrustServerCertificate=no`) and the
  approved identity/authentication mechanism. Never print the value.
- `TIER_ONE_TENANT_ID`: required UUID for the deployment's tenant. Every record,
  event, read, mutation and replay is scoped to this binding, not a caller header.
  `sql-persistence.env.yaml` binds the current KoreNet tenant; change it explicitly
  for another tenant deployment. One store instance does not serve multiple tenants.
- `TIER_ONE_REQUIRE_PERSISTENCE=true`: prevents unconfigured memory mode.
  A configured database failure always raises, even when this option is false.
  Legacy PostgreSQL configuration without SQL configuration is rejected.

Apply `migrations/001_workspace_sqlserver.sql` through the approved migration
process before starting the service. It is static and rerunnable; startup only
queries the expected columns, never creates or alters production tables. Give the
runtime identity only the approved DML permissions, not schema ownership/DDL.

The local environment fragment is a handoff artifact, not a deployed manifest.
The external deployment still needs its PostgreSQL environment reference replaced
and the SQL secret binding verified by the deployment owner. No secret was read,
database copied, migration applied to production, or deployment performed here.

## Storage Contract

| PostgreSQL | SQL Server |
| --- | --- |
| UUID | uniqueidentifier |
| JSONB | nvarchar(max) with ISJSON checks |
| TIMESTAMPTZ | datetimeoffset(7), bound as ISO strings |
| TEXT | Unicode nvarchar; binary collation for identifiers/keys |
| `%s`, JSONB casts | `?` parameters, explicit datetimeoffset casts |
| advisory transaction lock | transaction-owned sp_getapplock |

Amounts remain JSON strings or exact decimal strings; no numeric float conversion
or rounding is introduced. Imported data must retain its tenant assignment, UUIDs,
versions, original audit snapshots and timestamp offsets. This migration provisions
schema only; historical data transfer and reconciliation are not included.

Record writes and immutable audit events commit in one transaction. Tenant-qualified
idempotency locks serialize duplicate requests before replay lookup; record locks
and optimistic version predicates protect updates/deletes. Unique tenant/key and
tenant/record/version constraints are the final guard. Failed or ambiguous commits
are not automatically retried; a caller retry must use the original key. Replay
returns the original event snapshot and rejects another operation/resource/record.
As before, same-target same-operation retries do not compare request body contents.
Deletes are soft deletes; audit history and delete replay remain available.

## Local Verification

Run `python -m pytest services/tier-one-trading/test_workspace_store.py -q`.
These tests use local doubles, never configured database connections.

For actual T-SQL validation on Windows, set `TIER_ONE_TEST_LOCALDB=1` and run
`python -m pytest services/tier-one-trading/test_workspace_sqlserver.py -q`.
The opt-in fixture uses only `(localdb)\\MSSQLLocalDB` and a uniquely named
`tier_one_test_<uuid>` database, reapplies the migration, and drops it in teardown.
It ignores production connection-string environment variables. This checks local
SQL syntax and storage behavior, not Azure identity, production TLS, or deployment.
If this Windows host only has Driver 17, explicitly set
`TIER_ONE_TEST_ODBC_DRIVER=ODBC Driver 17 for SQL Server` for LocalDB tests only.
This does not validate Driver 18 packaging or change the runtime driver requirement.