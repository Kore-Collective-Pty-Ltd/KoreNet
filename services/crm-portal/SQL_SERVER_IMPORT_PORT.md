# CRM SQL Server Import Source Port

## Implemented Boundary

`POST /api/import/korenet` now reads its five source databases with pyodbc through
`import_sources.py`. All 55 named reads are static T-SQL in
`import_source_queries.py`. The optional `public.vault_forced_credits.created_at`
column uses an explicit, schema-qualified metadata probe and two static SELECTs.
No PostgreSQL SQL is translated at runtime. Source errors stop the route with 503
before any destination write and are logged with correlation context and routed
through the existing EventBus publisher and configured Teams webhook.

The current candidate also selects SQL Server for the main CRM pool, the payroll
Fabric writer and the crypto reconciliation reader. Main startup is a read-only
schema-contract check; migrations and legacy seeds are not applied automatically.
The main T-SQL catalog and explicit refusal records are maintained in
`main_pool_catalog.json` and `main_pool_port_report.json`. The payment sync route
still fails closed pending owner decisions. Do not describe this as full functional or
production cutover acceptance. Existing destination transformations still require
independent end-to-end precision review.

## Explicit Source Configuration

Set each setting to its own reviewed SQL Server ODBC connection string. There is
no fallback to the old PostgreSQL settings and no inferred database-name rewrite.

| Source | Setting |
| --- | --- |
| Vault source | `KORENET_CRM_VAULTS_SQL_CONNECTION_STRING` |
| Payment cases | `KORENET_CRM_PAYMENTS_SQL_CONNECTION_STRING` |
| Fabric import source | `KORENET_CRM_FABRIC_SQL_CONNECTION_STRING` |
| Blockscout | `KORENET_CRM_BLOCKSCOUT_SQL_CONNECTION_STRING` |
| Genesis registry | `KORENET_CRM_REGISTRY_SQL_CONNECTION_STRING` |

All five settings are required by the route. Use the deployment's approved
identity/secret injection, ODBC Driver 18, encrypted transport, certificate
validation, and an identity granted SELECT only. Do not put credentials in source
or test files. Both service Dockerfiles install unixODBC and Microsoft's driver
on Debian 12. Native-driver tests now exercise disposable Azure SQL (Basic) databases with Entra token auth;
that does not verify container startup or production database permissions.

The main setting is `KORENET_CRM_SQL_CONNECTION_STRING`. The separate secondary
settings are `KORENET_CRM_FABRIC_WRITER_SQL_CONNECTION_STRING` and
`KORENET_CRM_CRYPTO_SQL_CONNECTION_STRING`. No connection is derived by changing
a database name or falling back to a PostgreSQL variable.

Intelligence collections now use `crm.crm_intelligence_records` through the
same main SQL setting and an explicit UUID `KORENET_CRM_TENANT_ID`. Every query
is scoped to that configured tenant; collection names and identifiers are
validated before SQL. Normal registration has no JSON or LocalDB fallback.
Injected file stores remain available for tests and reviewed offline tooling.
The adapter reuses the host's async bridge and SQL pool authentication, preserves
Decimal values as exact JSON strings, and routes sanitized, correlated errors
to `korenet-infrastructure-errors` through the existing EventBus publisher.

`migrations/003_crm_intelligence.sql` is additive and operator-applied, never
executed at startup. Its rollback refuses a populated table. Apply it only in
the approved migration scope, with reviewed permissions. Existing JSON files
are **not imported automatically**: inventory and independently validate their
tenant ownership and data transfer before live cutover. No data transfer or
production schema change is implied by this implementation.

## Legacy Intelligence Inventory

From `services/crm-portal`, supply an actual frozen snapshot directory and a new
report path:

```powershell
python tools/crm_parity.py --intelligence-json $snapshotDirectory --out $newReportPath
```

This mode opens no database connection and does not import, repair, rename or
rewrite records. It expects one JSON object per known collection file: customers,
accounts, contacts, opportunities, communications, contracts and leads. Missing
files remain `UNKNOWN` with null counts, not zero. Duplicate keys, non-finite
numbers, invalid identifiers, malformed JSON and record/key mismatches fail.
Files larger than the documented 32 MiB processing limit also fail rather than
being partially inspected. Fractional JSON numbers are parsed with Decimal; the
input bytes, identifiers and timestamps are not normalized or changed.

Reports contain collection names, source hashes, counts and sanitized error
categories, not record contents or identifiers. Each successfully parsed file
is re-read to detect source changes. Existing output files and collection-source
paths cannot be overwritten. A frozen snapshot is still required; this check is
not a distributed snapshot guarantee.

Source shape may pass while overall migration status remains `UNKNOWN`:
`tenantOwnershipVerified`, `dataEquivalenceVerified` and `migrationReady` stay
false. Exit code 1 indicates invalid source evidence; exit code 2 indicates
unverified migration readiness or rejected CLI arguments. This inventory is not
authorization to copy data or perform cutover.

## Schema and Cutover Prerequisites

`import_source_schema.json` lists the exact source/table/column requirements and
the SHA-256 of each original SELECT. Unqualified PostgreSQL tables are explicitly
mapped to `dbo`; all explicit schemas (`public`, `ledger`, `ops`, `payments_sa`,
`card_issuance`, `reconcile`, `treasury_crypto`, `genesis_finalization`) are retained.
The operator must provision those schemas or reviewed compatibility views. No
data or identifier is generated by this implementation.

Fabric requires **both** `public.Vaults` and `public.vaults` with their distinct
quoted/lowercase column contracts. A case-insensitive destination cannot hold
both names; use an owner-reviewed case-sensitive schema/database design or
explicitly approve a changed static mapping before cutover. No silent merging.

Owner-reviewed migration evidence must establish numeric precision/scale, counts,
identifiers, tenant/owner links, JSON text, binary hashes and timestamp equivalence
against the actual source. Financial fields must use exact numeric types, not
float/real or an assumed fixed money scale. Timestamp-with-time-zone fields must
use `datetimeoffset` with at most microsecond precision; the adapter preserves the
offset and refuses sub-microsecond loss. Driver-decoded Decimal values are not
rounded or converted by the reader.

The SELECT-only preflight checks actual database identity, case-exact column
presence and exact numeric types. It exposes precision/scale for human comparison;
`dataEquivalenceVerified` always remains false. It creates no tables or records:

```powershell
python import_preflight.py vaults
python import_preflight.py payments
python import_preflight.py fabric
python import_preflight.py blockscout
python import_preflight.py registry
```

These source preflight commands were **not run against production databases**.
Schema readiness is not source/data equivalence or authorization to cut over.
Keep data migration, configuration changes and live cutover separately reviewed.

## Offline Validation

Run from `services/crm-portal`:

```powershell
python -m pip install -r requirements-test.txt
python -m pytest --override-ini addopts= --confcutdir=. tests test_crm_intelligence.py -q
python -m py_compile app.py sqlserver_store.py import_sources.py import_source_queries.py import_preflight.py
```

Tests use fake ODBC connections and AST-extracted route code, not app startup.
They cover static SELECT catalog completeness, optional-column branches, exact
Decimal and timestamp values, transaction/cancellation behavior, explicit config,
sanitized correlated errors, and fail-closed destination access.

Native main and secondary checks are Azure SQL-only and require explicit opt-in.
They create and delete uniquely named disposable Azure SQL databases, so execute
them only within an approved cloud test scope. LocalDB is not supported. Main
checks compile static and allowlisted template plans against the authored schema.
From `services/crm-portal`:

```powershell
$env:CRM_TEST_AZURE_SQL = '1'
python -m pytest --confcutdir=. -o addopts='' tests test_crm_intelligence.py -q
```

The fixtures remove only the disposable databases they created. They submit no
production transactions. Real SQL validation exposed two errors in the original secondary crypto SELECT:
the PostgreSQL `public` schema had been retained, and SQL Server's built-in
`OPENJSON` was incorrectly qualified as `dbo.OPENJSON`. The candidate now uses
`fabric.crypto_transactions` and unqualified `OPENJSON`, matching the existing
`korenet_fabric/public -> fabric` mapping in
`KoreNet.Common/Persistence/KoreDb.SchemaMap.g.cs`. The preflight and disposable
fixture use that same schema. No source data or production schema was altered.

The ODBC adapter preserves Decimal values and datetimeoffset offsets/microseconds.
Cancellation waits for the native operation to finish before rollback and close,
including repeated cancellation requests. Invalid pool sizes are rejected before
acquisition rather than creating a permanently blocked semaphore.
Datetimeoffset decoding is registered by every `Connection`, including direct
connections used in relational validation, rather than only by `Pool.acquire`.

Historical LocalDB results are not Azure SQL acceptance evidence. The supported
native validation path is `CRM_TEST_AZURE_SQL=1`; without that opt-in, database
integration tests skip rather than use a local database. Production equivalence
and full-host startup require separate verification.

Intelligence SQL behavior has offline coverage for exact values, parameter
binding, failure routing, invalid identifiers and configuration, corrupt
records, and rejected local connections. Its opt-in Azure integration test
exercises migration reruns, restart reads, tenant isolation, large JSON payloads,
transaction rollback and guarded schema rollback. A skipped Azure test is not
native acceptance or evidence that existing JSON data has been migrated.

## Remaining release gates

The main catalog is bound to the canonical `crm` schema
(`korenet_crm.public -> crm`), not `dbo`. Four of the five previously refused
main routes are now mapped from production evidence; `api_onekore_sync_payments`
(`CRM_20744`) still fails closed pending owner decisions. A porting defect that
turned `$5` inside a literal into a bind marker (`CRM_6461`, `CRM_7963`) is fixed.
See `CRM_SQL_MAPPING_REVIEW.md` for every mapping, the production evidence and
the open decisions (timestamp type, missing columns, PNR state table, payment
sync, connection identity, data parity). `migrations/002_crm_prod_alignment.sql`
is a prepared, unapplied additive migration for production. No column type,
identity or value is invented.

Historical production-shape validation and unresolved PNR schema decisions are
recorded in `CRM_SQL_MAPPING_REVIEW.md`. Those results do not establish a current
Azure SQL integration pass or authorize applying migration 002.

Production requires approved schemas, source/data parity, least-privilege
identities for each actual database, exact-value workflow checks, immutable
candidate provenance and a correctly scoped confirmed rollout with signed
approval and fresh PNR preflight. Local compilation is not migration approval,
and a go-live-server confirmation does not authorize CRM cutover.

## Immutable runtime candidate

Recorded candidate (predates the intelligence SQL adapter; not a build of the
current worktree) — source commit `a809c387fb` (clean `git archive` context),
ACR build `df8kk`:

```text
korenetsacr.azurecr.io/crm-portal@sha256:827702b92f74050ad7a60078645a6efee9364ac44db12154458568c96e875846
```

ACR smoke run `df8km` passed under UID 1001, read-only root filesystem and no
network: ODBC Driver 18 present, 422 plans with only `CRM_20744` refused, no
`dbo.` or `$<digit>` in any plan, mapped plans accepted by the runtime adapter,
`crm` schema validator binding, and application syntax. It did not start the
app or connect to a database. It is not deployable until the open decisions in
`CRM_SQL_MAPPING_REVIEW.md` are resolved.

Superseded candidate — source commit `9456da314b5f45eb4326fe426338599892776643`.
ACR build `df8kg` produced:

```text
korenetsacr.azurecr.io/crm-portal@sha256:e332c245ee196a481f3d94d937c769cd0c9e60907cb4ee9c761409ae669b6a4d
```

ACR smoke run `df8kh` passed under UID 1001 with a read-only root filesystem.
It verified ODBC Driver 18, SQL catalog/schema imports, exact Decimal binding,
the canonical crypto query, retained refusal records and application syntax.
It did not import/start the full app, connect to a database or submit a financial
operation. This is a runtime packaging candidate, not a production release or
evidence of source-data migration. No live deployment image was changed.

`tools/convert_import_sources.py` is the one-time **offline** conversion tool that
produced the catalog and route rewrite. It scopes itself to exactly five legacy
source pools, accepts literal SELECTs only, and rejects unexpected dynamic SQL.
Do not rerun it against the already converted app: it refuses that wider rewrite.
Future changes should edit/review static T-SQL and update the schema contract with
independent source evidence, not introduce a runtime translator.