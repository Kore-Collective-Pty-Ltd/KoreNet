# NCD MSSQL Source Handoff

CorrelationId: e6d7a352-4977-4d63-a8c3-260f42e6600e

## Runtime Contract

Production uses `NCD_SQL_WRITER_CONNECTION_STRING` and `NCD_EVENT_TENANT_ID`.
The connection must identify the intended SQL database, use existing authorized
authentication, and be projected through the existing secret configuration.
Do not print it. This change provisions no identity, secret, permissions or host.
ODBC Driver 18 and pyodbc are required by the runtime.

The dashboard compatibility API delegates to `ncd_sql_store.NcdSqlStore`.
The platform uses `_SqlStore`, not JSON files. SQL reads never seed from files.
`NCD_PERSISTENCE_TEST_MODE=true` is exclusively for isolated legacy tests, not
production rollback. There is no production PostgreSQL fallback.

Protected dashboard writes retain NCD ID and KoreID, compare the entire expected
document under a database lock, enforce tenant-scoped identifier uniqueness, and
write immutable revisions and the enabled outbox in the same transaction.
The existing human registration/evidence/maker-checker validation is unchanged.
SQL global-ISIN updates require an explicit `expected_payload`; blind replacements
are rejected. Platform updates require a preceding read of the original record.

## Migration Prerequisites

`migrations/20261012_ncd_sql_v1.sql` is a versioned, idempotent schema artifact.
It was not executed. Validate it against a disposable SQL database, including
simultaneous writers, duplicate identifiers, outbox leases and rollback failures,
before requesting governed production provisioning.

Export a quiesced, approved source snapshot with original instrument documents,
global ISIN registry, revisions, dashboard audit records, platform collections,
platform audit chain, ordering and all outbox/inbox state. Retain the original
identifiers, financial representations, timestamps and source export unchanged.
There is no automatic data importer. Bulk replacement is deliberately rejected.
Plan an explicit transactional import preserving historical revision IDs and
hashes; do not emit new bank registration or finality claims during import.

`reconcile_registry(source)` compares all original instrument documents by NCD ID
without rounding or inferred values. Duplicate source identities fail validation.
Missing, extra and changed records must be resolved before any cutover decision.
This check alone does not attest the global registry, audit or outbox migration.

## Recovery

`restore_revision` appends a new protected version using an immutable prior
snapshot; it does not delete history or alter bank state. The caller must provide
the expected current document and actor. Preserve source backups and export the
SQL target before any approved recovery. No authority declaration was changed.

The relay CLI chooses the SQL writer when configured. Its existing job renderer
still carries legacy PostgreSQL environment wiring and must be separately
updated before deployment; no deployment manifest was changed here.

## Isolated Verification

Run from the repository root with `NCD_PERSISTENCE_TEST_MODE=true`:

```powershell
python -m pytest tests/test_ncd_single_instrument_isolation.py tests/test_ncd_event_outbox.py services/ncd-portal/tests/test_ncd_sql_store.py -o addopts='' -q -rs
```

Measured: 131 passed, 14 skipped. Skips require an explicitly isolated PostgreSQL
instance for legacy outbox integration tests. SQL checks here use fake connections;
they do not prove SQL server execution, live concurrency, data migration or delivery.