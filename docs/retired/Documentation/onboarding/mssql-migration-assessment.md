# PostgreSQL → MSSQL Migration Assessment (§1)

Directive: **Microsoft SQL Server / Azure SQL is the exclusive relational
standard.** No new feature may depend on PostgreSQL. This report identifies
current PostgreSQL usage, assesses migration feasibility, and defines the path.

## Inventory of PostgreSQL usage

| Surface | Finding |
|---|---|
| Project references | ~113 `*.csproj` reference `Npgsql` / `Npgsql.EntityFrameworkCore.PostgreSQL` (excluding stub/build-context trees) |
| Core data layer | `Fabric.Data` — `Npgsql.EntityFrameworkCore.PostgreSQL` v10; backs `KoreNet.API` and dozens of `*.Module` services |
| Dedicated Postgres project | `src/KoreNet.Persistence.Postgres` — provider-specific persistence for newer modules |
| Health checks | `KoreNet.API` — `AspNetCore.HealthChecks.Npgsql` |
| Python services | `.buildctx-edge/korenet_infrastructure` + services use psycopg/sqlalchemy (audit required per service) |
| Tests | `KoreNet.Data.Migrator.Tests/PostgresMigrationIntegrationTests.cs`, `KrptPostgresFixture` — migration tooling already exists |

## Migration vehicle — already built

`KoreNet.Common/Persistence/KoreDb.cs` is a provider-abstraction layer that
implements exactly this directive's intent:

- `KORENET_DB_PROVIDER` / `KoreDb:Provider` defaults to `sqlserver`;
  `mssql`/`azuresql` are aliases. PostgreSQL requires an explicit legacy or
  rollback selection. Blank or unsupported provider values fail closed.
- `UseKoreDb` is a drop-in replacement for per-module `UseNpgsql` — already
  wired through ~40+ services (`BankOnboarding.Module`, `KoreNet.API`,
  Sentinel/Watchdog/LiquidityCard/etc.).
- `KoreDb.Sql()` translates PostgreSQL idioms to T-SQL (LIMIT, casts, NOW(),
  ILIKE, ON CONFLICT DO NOTHING → unique-violation swallow); write-path
  constructs needing hand ports (ON CONFLICT DO UPDATE, FOR UPDATE,
  SKIP LOCKED) throw — fail-closed by design.
- `KoreDb.SchemaMap.g.cs` maps source databases → consolidated target schemas
  (`korenet_fabric` → `fabric`).

Assessment: **migration is feasible and partially architected.** The dominant
cost is not code — it is data migration, validation and cutover per database.

## Migration plan (per §1)

1. **Freeze new PostgreSQL surface** — enforced for new work: this module
   (`UniversalOnboarding.Module`) compiles against `Microsoft.EntityFrameworkCore.SqlServer`
   only; CI should gate new `Npgsql` references (add a repo lint rule).
2. **EF model conformance** — `FabricDbContext` must be verified provider-clean
   (Npgsql-specific annotations: `jsonb`, `citext`, `xmin` concurrency tokens,
   array types). Produce a SqlServer migration alongside the Postgres ones and
   diff the generated model — every divergence is a work item.
3. **Schema translation** — use `KoreDb.SchemaMap` + generated T-SQL DDL;
   convert `jsonb`→`nvarchar(max)` + `ISJSON` checks, `uuid`→`uniqueidentifier`,
   `timestamptz`→`datetime2`, `serial`→`IDENTITY`, arrays→JSON columns.
4. **Data migration** — `KoreNet.Data.Migrator` already has Postgres
   integration fixtures; extend to paired read/write validation
   (row counts, key sets, checksums, constraint parity).
5. **Dual-run & cutover** — `UseKoreDb` lets each service flip provider by
   config; cut over service-by-service behind the existing health gates,
   retaining PostgreSQL read-only as rollback until proven (per directive:
   retain rollback until migration is proven).
6. **Python services** — same inventory → pyodbc/`pymssql` or route through
   .NET data services; do not expand SQLAlchemy/PostgreSQL usage.

## Default-provider cutover

The shared `KoreDb` entry points now consistently select SQL Server when no
provider is supplied: EF options, connections, data sources and timestamp SQL.
Configure the SQL connection through the existing Key Vault-backed
`KORENET_SQL_CONNECTION_STRING` or named SQL connection configuration before
rollout. A missing SQL connection must not fall back to a PostgreSQL connection.

Payment Confirmation Fabric uses MSSQL exclusively (`PCF_DB_PROVIDER=mssql`),
with pyodbc and Microsoft ODBC Driver 18 in its container. Its deployment
requires the SQL secret reference; PostgreSQL variables are not a fallback.
The legacy adapter remains migration/rollback source code, not the active PCF
read path.

Changing defaults is not evidence of a completed data migration. Per-service
schema/data parity, immutable candidate images, health checks and rollback
evidence are still required before confirmed runbook execution. Explicit legacy
configurations and adapters must be inventoried and migrated separately; do not
represent the entire live estate as SQL-only from this code change.

## Onboarding startup repair

The shipped SQL schema enforces `FK_templates_parent`, but the original EF model
did not describe that relationship. Catalogue insertion could consequently fail
with SQL error 547 during startup. `TemplateInheritanceConfiguration` now maps
the parent business key to `TemplateKey`, so EF orders parent and child inserts.
No foreign key is disabled and no existing template is deleted.

The default settings also no longer supply an empty `OnboardingSqlDb` value
that can shadow the existing SQL environment-variable fallback. Operators still
must supply a valid SQL connection through the approved secret references.

Run the startup regression against a disposable Azure SQL test database (Entra token auth; az login first):

```powershell
$env:KORENET_RUN_AZURE_SQL_TESTS = 'true'
dotnet test UniversalOnboarding.Module.Tests\UniversalOnboarding.Module.Tests.csproj --filter FullyQualifiedName~CatalogueStartupTests
```

The relational test seeds the complete catalogue with the parent foreign key
enabled, repeats the seed and verifies there are no missing parents. It removes
only its uniquely named test database. This is not a production migration or
approval to alter production data.

## PCF production readiness prerequisites

PCF separates `/health` liveness from `/readyz` readiness. Readiness requires an
MSSQL evidence connection, a separately provisioned evidence-writer connection,
approved registered sources, verified JWT ingest authentication, Service Bus
transport and a successful bounded SQL probe. A failed SQL probe emits a
sanitized infrastructure error; credentials must not appear in probe responses.
The container includes pyodbc, PyYAML, PyJWT crypto and Azure Identity for these
runtime paths.

The canonical source registry currently declares `sources: []`. Do not invent
bank registrations or approval references to make readiness pass. Provision the
approved source registry through `PCF_LEDGER_SOURCES_CONFIG`, the dedicated
`PCF_LEDGER_SQL_WRITER_CONNECTION_STRING`, and the existing JWT/Service Bus
configuration using the approved identity and secret-projection paths.
Read-only evidence credentials must never be repurposed for writer access.

## What this implementation does

- New relational persistence: **Azure SQL / SQL Server only** (`registry`,
  `policy`, `onboarding`, `dsm`, `audit` schemas; canonical DDL in
  `sql/001_universal_onboarding_mssql.sql` — temporal tables, rowversion,
  uniqueidentifier, datetime2, check constraints).
- Existing PostgreSQL onboarding stores (`UnifiedOnboarding` entities on
  `FabricDbContext`) are classified **MIGRATION_REQUIRED** in the gap report —
  not expanded by this work.
- `databases.engine` is contract-enforced in three places: C# validation,
  T-SQL `CHECK` on the JSON payload, and drift detection flags any observed
  non-MSSQL engine as `critical`.
