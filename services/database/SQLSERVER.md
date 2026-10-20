# Database Service SQL Server Port

## Configuration

- Both services now require `KORENET_SQL_CONNECTION_STRING`, an ODBC connection
  string supplied by the existing runtime secret-reference mechanism. Use
  `Driver={ODBC Driver 18 for SQL Server}`, `Encrypt=yes` and
  `TrustServerCertificate=no`; retain the approved authentication and database
  identity. No PostgreSQL environment variable or embedded PostgreSQL credential
  is used by these services.
- The former embedded PostgreSQL connection targeted `korenet_main`. The target
  SQL Server database must be explicitly specified in the connection string;
  no destination database is inferred and no credentials are migrated.
- The anchor's previously unqualified `transactions` and `settlements` map to
  `dbo.transactions` and `dbo.settlements`. Confirm that mapping before cutover.
  Fabric-first persistence stays `korenet.transactions`; its latch stays
  `kore_control.autonomy_latch`.
- Identifiers are fixed by the supported statement catalog. Callers cannot supply
  identifiers, arbitrary SQL, PostgreSQL placeholders, or DDL. Supporting another
  operation requires a reviewed explicit T-SQL statement and tests; the adapter
  does not translate SQL.

## Semantics

The adapter retains asynchronous acquire/execute/fetchrow/transaction interfaces.
Each acquired connection has a single worker thread, a 30-second timeout, and
explicit commits/rollbacks. Acquisition is bounded to 20 connections. Cancelled
worker operations are drained before cleanup; cancelled explicit transactions
roll back. There is no automatic retry, particularly after an ambiguous commit.
Duplicate-key failures remain failures; this port introduces no upsert or new
idempotency guarantee. SQL Server's ODBC pooling remains driver-managed.

Amounts are bound as finite `Decimal`, never floats. `NUMERIC_ROUNDABORT ON`,
`ANSI_WARNINGS ON` and `XACT_ABORT ON` reject lossy SQL numeric conversions.
Timestamp parameters retain their ISO-8601 offset. Destination timestamp columns
must be `datetimeoffset`, and destination amount precision/scale must preserve
the source domain; neither schema nor scale is inferred here.

The Fabric-first latch reads with `HOLDLOCK` in the same explicit transaction as
the insert. Missing/non-ARMED rows still refuse writes. Fabric submission order,
cache behavior and existing caller identity boundaries are unchanged.

## Packaging

`Dockerfile.sqlserver` is a derivative of an explicitly supplied existing database
service runtime image, not a complete replacement for its dependencies. Build
context is `services/database`; supply `DATABASE_SERVICE_BASE_IMAGE` pinned to an
approved immutable digest. The base must be Debian 12 with Python/pip, generated
gRPC modules, Redis/RabbitMQ/MongoDB/Fabric dependencies and the existing entrypoint
in `/app`. The derivative installs Microsoft ODBC Driver 18 and pyodbc, copies the
owned implementation, and runs as UID/GID 1000. Existing network/certificate files,
SQL secret references and runtime mounts must be preserved by the packaging owner.
No manifests, shared requirements, secret references or deployment settings outside
this lane have been changed.

## Validation And Limitations

Run isolated tests from the repository root:

```powershell
python -m pytest -c NUL -p pytest_asyncio.plugin --confcutdir=services/database/tests services/database/tests/test_sqlserver_store.py -q
python -m py_compile services/database/database_service.py services/database/fabric_first_database_service.py services/database/sqlserver_store.py
```

The focused tests use driver doubles and execute the owned service method bodies
in an isolated AST harness; they do not prove full runtime imports, authentication,
real Driver 18 behavior or destination schema compatibility. The legacy Docker
integration suite still provisions PostgreSQL and is not SQL Server acceptance
evidence. Do not run it as a migration acceptance test.

Source DDL and reviewed destination schema were not supplied. No speculative
migration, schema creation, data copy, live query, secret access, build, or deployment
is performed. A schema owner must provide a versioned migration and prove exact
amount/timestamp preservation against a disposable SQL Server before cutover.

Pre-existing limitations remain: the anchor starts an insecure gRPC listener and
does not implement a tenant predicate; its protobuf has no tenant or idempotency
key. Fabric-first references initialization and operation methods absent from this
file, and uses protobuf fields not defined in the owned proto. Those are separate
contract/runtime blockers, not resolved by changing database drivers. Existing
non-SQL embedded credentials and error-routing gaps are outside this SQL port.