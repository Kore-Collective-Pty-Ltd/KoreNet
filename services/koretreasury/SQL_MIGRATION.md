# KoreTreasury SQL Server migration

## Implementation

KoreTreasury event persistence now uses SQL Server through pyodbc. It resolves
`KORETREASURY_SQL_CONNECTION_STRING` before `KORENET_SQL_CONNECTION_STRING`.
An explicitly configured but unreachable SQL database fails startup; it never
falls back to memory. A legacy PostgreSQL setting without SQL configuration is
rejected. In-memory mode remains available only when no persistence is selected,
and readiness labels that mode `volatile`.

The manifest requires `koretreasury-secrets/sqlConnectionString`. This is a
configuration prerequisite, not evidence that the secret has been provisioned.
The container installs Microsoft ODBC Driver 18 on Debian Bookworm and replaces
the psycopg dependency with pyodbc. Container build and production rollout have
not been performed by this change.

## Schema and data

Apply `sql/001_treasury_events.sql` through the existing approved migration path.
It creates `dbo.treasury_events` with an exact aggregate/version primary key,
unique event identity, positive version constraint, JSON validation and
`datetimeoffset(7)` timestamps. The migration is serialized with a transaction
application lock and is rerunnable. Runtime startup only checks the schema; it
does not execute DDL.

Before cutover, migrate the actual source event history into the approved SQL
destination. Preserve aggregate IDs, event IDs, versions, event types,
correlations, timestamps and complete envelopes. Verify contiguous version
sequences, key sets, row counts, envelope hashes and replayed aggregate state.
Do not point a live treasury service at an empty SQL table and call that a data
migration. No production source records were retrieved or copied during this work.

`sql/rollback/001_treasury_events.sql` refuses populated event history. After real
events exist, preserve them and use the approved application/configuration rollback
plan instead. The SQL-only application does not support switching a provider flag
back to PostgreSQL; retain a reviewed prior image and compatible data plan if a
rollback is required. Never recursively execute rollback scripts as forward DDL.

## Runtime guarantees and limitations

Appends use parameterized T-SQL inside a serializable transaction with
`UPDLOCK, HOLDLOCK` on the aggregate key range. The database checks expected count
and maximum version before inserting the batch. Memory state changes and event
publication happen only after successful persistence. Failed batches roll back.
Replay reads SQL on every load and validates contiguous versions and envelope
aggregate identity. Money values remain unchanged inside canonical JSON envelopes.

`/readyz` probes SQL persistence and returns 503 on a database/schema failure after
startup. Errors use sanitized infrastructure messages and existing error routing.
This does not establish end-to-end EventBus/Teams delivery or financial authority.
Existing propose-only financial boundaries remain unchanged.

## Validation

SQL Server tests use a disposable Azure SQL (Basic) `KoreTreasurySqlStoreTest_<hex>`
database on the KoreNet test server, authenticated with an Entra access token. The
fixture refuses to reuse an existing database and removes only its own database.
No production credentials, bank instructions or real treasury transactions are
used. Enable real SQL checks with `KORENET_RUN_AZURE_SQL_TESTS=true` (after `az login`).

Covered checks include startup failure, legacy-setting rejection, stream identity,
restart replay, exact amounts, stale versions, competing writers, atomic failed
batches, migration reruns, populated rollback refusal, empty/repeated rollback,
parsed manifest/dependencies, SQL probe failure and the readiness 503 response.

The final suite result is retained in `C:/Temp/koretreasury-sql-tests.xml`.
Reproduce from the repository root:

```powershell
$env:KORENET_RUN_AZURE_SQL_TESTS = 'true'
python -m pytest services/koretreasury --noconftest -o addopts='' -q --junitxml=C:/Temp/koretreasury-sql-tests.xml
Remove-Item Env:KORENET_RUN_AZURE_SQL_TESTS
```

## Delivery status

Store, schema/guarded rollback, dependency/container wiring, manifest and readiness:
IMPLEMENTED and locally TESTED. Approved SQL secret, production data parity,
immutable container image, correlated runtime event delivery, confirmed rollout
and post-deployment health: not CONFIGURED/DEPLOYED or verified by this work.
Other estate PostgreSQL stores remain separate migration candidates.