# Omega report-store SQL Server switch

## Scope

41 Omega report repositories now use SQL Server via the packaged `omega_sql.py`
adapter instead of asyncpg. This is a source and packaging change, not a production
data migration or deployment. Enterprise knowledge graph remains unconverted because
its conflict-update and graph-query semantics require a dedicated port. Non-Omega
PostgreSQL stores are outside this report-family switch.

## Relevant SQL types and indexes

Indexed text metadata and text primary keys use `nvarchar(256)`; values exceeding
that limit are rejected by SQL Server, never silently truncated. This covers report
IDs, severity/risk labels and indexed service/settlement references. Before production
migration, measure source lengths and reject the cutover if any actual value exceeds
256 characters. Extend the specific field and its indexing strategy when required.

Full report and signature JSON remain `nvarchar(max)`. PostgreSQL report JSON GIN
indexes become correlation-key covering indexes with the report column included.
These indexes preserve payload storage and correlation access but are not equivalent
to JSON containment indexes. Validate query plans for actual workloads before rollout.

Source schema/table pairs map to deterministic `dbo.<schema>_<table>` names. Preserve
this mapping during data transfer; changing database configuration does not copy data.
Generated migrations live at each service's `sql/001_report_store.sql`. They are
rerunnable, transactional and were executed twice in disposable SQL Server validation.
Runtime startup probes the provisioned tables rather than creating schema. No automated
destructive rollback is provided: retain report evidence and use an approved prior-image
and configuration rollback plan instead.

## Runtime and packaging

Each converted Settings class resolves `KORENET_SQL_CONNECTION_STRING`; service pool
settings now use SQL-named variables. Driver dependencies are pyodbc, and images install
Microsoft ODBC Driver 18 on Debian Bookworm. The shared adapter source is copied into
each service package because existing image build contexts are service-local.

Pool acquisition is bounded, query timeouts are explicit, parameters are bound through
pyodbc and each operation commits or rolls back. `ON CONFLICT DO NOTHING` report inserts
use serializable key-range locking with `UPDLOCK, HOLDLOCK`; identity reads use
`OUTPUT INSERTED`. Configured persistence failures propagate rather than silently
reporting successful storage. Optional disabled persistence keeps existing development
behavior; it is not production durability.

The converter is offline tooling using sqlglot. Runtime services do not translate SQL
or depend on sqlglot. It refuses unsupported SQL shapes rather than guessing. Any
future generated change requires schema, query and service validation before applying.

## Validation and remaining gates

The post-switch SQL validation run passed 13 checks, including all 41 report schemas
executed twice, adapter insert/query behavior, parameter ordering, complete 10,002-character
payload preservation, overlong metadata rejection and connection lifecycle behavior.
JUnit evidence: `C:/Temp/omega-sql-validation.xml`.

All 41 converted service suites passed: 600 tests, zero failures, zero errors and
zero skips. Planetary observability originally had no collected tests; three focused
SQL settings, parameterized save and startup-failure checks were added and passed.
Per-service test results are retained as `omega-<service>-tests.xml` in the local temporary
directory. A structural family check also verifies matching packaged adapters, SQL
settings, migration files and ODBC dependencies. Schema and service tests
do not constitute live report ingestion, external dependency, container build or deployed
health evidence.

Before production: provision approved SQL identity/connection projection, migrate and
compare actual source key sets and report hashes, check metadata lengths, verify destination
collation and isolation requirements, validate consumer configuration, build immutable
images, test live report save/query and obtain the approved rollout confirmation with
passing PNR preflight. No financial state, live database, bank authority, agent grants or
production workload was changed by this source conversion.