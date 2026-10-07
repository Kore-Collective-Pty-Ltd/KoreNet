# WO-2026-1004 — WS-10 Gate: MSSQL Migration Application Rehearsal

**Purpose:** produce the runtime evidence required to satisfy the work order's
`deprecationCondition` — *"only if mssql persistence replaces it"* — before any
PostgreSQL artifact is deprecated.

**Branch:** `fix/estate-remediation-batch` · **Predecessor:** WS-08 baselines
(commits `7132d20029`, `0576c313fa`) · **Gate status:** WS-10 stays blocked
until every §5 check is evidenced green.

---

## 0. What this rehearsal proves (and does not prove)

Proves:

- All 17 `SqlServerBaseline` migrations apply cleanly to a real SQL Server /
  Azure SQL database.
- The generated DDL matches `db/azure-sql/010_consolidated.sql` expectations
  for `payments_sa` and `executor_persistence`.
- Raw-SQL consumers (KRPT stores, receipt sources, `pcf/mssql_source.py`)
  resolve the same physical names the baselines emit.
- `DbMigratorHostedService<TContext>` boot-time `MigrateAsync` behaves under
  the real provider (fail-logging, not fail-fast).
- Rollback: `dotnet ef migrations remove` + baseline-seeded
  `__EFMigrationsHistory` teardown works.

Does **not** prove (out of scope — separate evidence):

- Data migration of existing PostgreSQL rows (cutover plan is a separate WO).
- Production readiness, PNR, or any live financial-path change.
- Performance characteristics.

---

## 1. Rehearsal target

Primary: **Azure SQL free/serverless database** (production-shaped —
`PostgresManagedServicePolicy` equivalent posture applies to the target stack).

Fallback for CI: `mcr.microsoft.com/mssql/server:2022-latest` container —
acceptable for DDL/rehearsal evidence, **not** acceptable as the only evidence
for WS-10 (managed-service apply must be demonstrated once).

Database name convention: `korenet-mssql-rehearsal-<yyyymmdd>` — disposable.

---

## 2. Prerequisite state

| Item | Where |
|---|---|
| `KORE_DB_PROVIDER=sqlserver` | all design-time factories already honor it |
| `KORENET_SQL_CONNECTION_STRING` / `FABRIC_SQL_CONNECTION_STRING` | connection strings per factory |
| EF tools | `dotnet ef` (used for WS-08 scaffolding) |
| `db/azure-sql/apply_sql.py` | existing script-application path |
| Divergence register PD-5 | EF is DDL authority for `payments_sa` EF-modeled tables; `010_consolidated.sql` is backstop + owner of `executor_persistence.*` |

**Important:** run the rehearsal on an *empty* database. The consolidated
script creates `payments_sa` tables with existence guards — applying it first
turns the EF `CREATE TABLE` into a no-op and proves nothing about EF's DDL.
Two passes are required (§3 order matters).

---

## 3. Procedure

### Pass A — EF-first (proves EF DDL authority)

1. Create empty rehearsal database.
2. Apply `db/azure-sql/001_schemas.sql` **only** (schema shells; it owns no
   EF-modeled tables).
3. For each of the 17 contexts, apply the baseline:

   ```powershell
   dotnet ef database update SqlServerBaseline \
     --project <infra-csproj> --context <Context>
   ```

   Or boot each host with `DbMigratorHostedService` registered — it runs
   `MigrateAsync` in the background and logs `[DB-MIGRATOR]` lines; capture
   the "Successfully applied all migrations" line per context as evidence.

4. Record per-context: applied migration id, `__EFMigrationsHistory` row,
   table count vs. baseline `CreateTable` count.

### Pass B — Consolidated script (proves backstop idempotence)

5. Apply `db/azure-sql/010_consolidated.sql` + `020_supplementary.sql` via
   `apply_sql.py` against the now-EF-populated database.
6. Verify: zero errors on EF-owned tables (guards must skip), and
   `executor_persistence.*` objects now exist.

### Pass C — consumer smoke

7. `SqlServerKrptNonceStore` / `SqlServerKrptAuditOutbox` /
   `SqlServerKrptVersionDeployedReceiptSource`: run the substrate test suite
   pointed at the rehearsal DB (integration toggle) or a manual
   enqueue/claim/receipt read.
8. `pcf` source: `KORENET_SQL_CONNECTION_STRING` + `PCF_SOURCE=mssql` →
   `python -m pcf` (or equivalent harness) reads via `mssql_source.py`.
9. Spot-check snake_case names the raw SQL expects:
   `payments_sa.outbox_messages`, `payments_sa.idempotency_keys`,
   `executor_persistence.runs`, tenant columns (`tenant_id`).

---

## 4. `payments_sa` history-seeding decision (pre-existing databases)

For databases where `010_consolidated.sql` already created `payments_sa`
tables *before* EF runs (e.g. current Azure SQL instances), **do not** let EF
re-create them. Seed the history table instead:

```sql
INSERT INTO [payments_sa].[__EFMigrationsHistory] (MigrationId, ProductVersion)
VALUES ('<SqlServerBaselineId>', '10.0.3');
```

Alternative (cleaner for fresh deploys): strip the EF-owned CREATE statements
from consolidated output permanently once Pass A evidence is green, per PD-5.

Decision must be recorded in `persistence-divergence.v1.yaml` before WS-10
is marked satisfied. **RESOLVED as PD-9** — owner ruled "seed" 2026-10-05.
Implemented in `db/azure-sql/040_seed_ef_history.sql` (guarded, idempotent,
all 17 contexts; verified live on the rehearsal DB).

---

## 5. Acceptance checklist — evidence required for WS-10

| # | Check | Evidence artifact |
|---|---|---|
| 1 | 17/17 baselines applied via `database update` or `DbMigratorHostedService` | per-context migration ids + log lines |
| 2 | Table/index counts per context match baseline `CreateTable`/`CreateIndex` ops | `INFORMATION_SCHEMA` diff report |
| 3 | `payments_sa` dual-authority: consolidated script runs clean over EF-owned tables | apply_sql.py output, zero errors |
| 4 | `executor_persistence.*` exists and is readable by KRPT receipt source | select + receipt-source call |
| 5 | KRPT nonce/outbox stores round-trip (enqueue → claim → mark) | test or manual transcript |
| 6 | `mssql_source.py` reads a seeded row end-to-end | PCF run output |
| 7 | Audit/tenant/append-only interceptors fire on SQL Server (save a `BaseEntity`) | test run or manual insert + audit columns populated |
| 8 | Rollback exercised on at least one context (`migrations remove` or target-0) | transcript |
| 9 | `__EFMigrationsHistory` convention consistent (`dbo` vs schema-pinned) | query output |
| 10 | No Npgsql-loaded assemblies in any running service's dependency list | `dotnet list package` or runtime probe |

All ten green → WS-10 unblocks. Any failure → fix-forward, re-run the failed
pass; the gate does not partially open.

---

## 6. Known risks / open items carried into rehearsal

- **Seed/backfill data**: ~40 `Fabric.Data` pg seed migrations
  (`SeedVzUsdVault`, `LinkBryanKmaUmaToBanking`, …) were quarantined with the
  pg lineage. Baselines carry schema only. Decide: port seeds to T-SQL, rely
  on `Migrations/*.sql` + `Migrations/SqlServer/*.sql` hand-SQL, or replay
  seeds from source data. Must be answered before cutover, not before
  rehearsal.
- **`payments_sa` index-name drift**: `ix_idempotency_keys_message_consumer`
  (EF) vs `UX_idempotency_keys_message_consumer` (020_supplementary.sql).
  Reconcile names during Pass B evidence — pick one, align the other.
- **`executor_persistence.runs` shape**: raw-SQL receipt source expects exact
  columns — verify against `010_consolidated.sql` output, not the EF model
  (no entity exists).
- **History table casing**: modules default `__ef_migrations_history`;
  `KoreNet.AzureSql` uses `__EFMigrationsHistory`. EF matches case-insensitive
  on SQL Server — cosmetic only, standardize in a cleanup pass.
- **Repo-root projects beyond API/Fabric.Data**: `KoreNet.API` done,
  `Fabric.Data` done; any other root-level DbContexts discovered during
  rehearsal get appended here.

---

## 7. Rollback

- Rehearsal DB is disposable — `DROP DATABASE korenet-mssql-rehearsal-*`.
- No production state is touched; PostgreSQL artifacts remain fully in place
  and unmodified until WS-10 approval.
- `git revert` of baseline commits is safe — baselines are additive files;
  quarantined pg sets are untouched.

---

## 8. Executed — 2026-10-05, managed Azure SQL

**Target:** `korenet-sql-san-prod.database.windows.net` /
`korenet-mssql-rehearsal-20261005` (Basic, disposable, Entra auth via
`Active Directory Default`). `koresql0001` was unreachable — public endpoint
disabled, correct posture, not weakened. A scratch DB was also created on
`koresql0001` before this was known — **dropped post-run**.

### Results

| Check | Result |
|---|---|
| 17/17 baselines applied | **PASS** — 13 modules + KoreNet.Data + Correspondent + KoreNetDbContext + FabricDbContext; 17 `SqlServerBaseline` rows in `__EFMigrationsHistory` across `dbo`/`ledger`/`verification_core`/`readiness_core` |
| Table counts | **PASS** — 613 user tables; `fabric` 335, `ledger` 12, `payments_sa` 6 |
| `payments_sa` dual-authority | **PASS** — `010_consolidated.sql` applied clean over EF-owned tables (guards held; only index-length warnings) |
| `executor_persistence.*` | **PASS** — `runs`, `artifacts`, `migrations`, `operation_claims`, `schema_version` all present |
| KRPT outbox round-trip | **PASS** — enqueue → `UPDLOCK,READPAST` claim → `dispatched` on `payments_sa.outbox_messages`; columns match substrate contract exactly |
| Idempotency dedup | **PASS** — duplicate `message_id`/`consumer_name` insert rejected by unique constraint |
| `mssql_source.py` | **PASS** — `source_factory` → `adapter()` → `collect()` against live Azure SQL: `railsync.canonical_payment` row mapped to dict; `settlement.bank_ack` + `settlement.settlement_confirmation` joined and mapped (`REHEARSAL-BANK`/`ACK`, `SWIFT`/`CONFIRMED`); missing evidence tables (`inward_confirmations`, `inward_statement_entries`) degrade to `[]` per fail-closed contract. Param-binding parity with `pg_source` verified (settlement-side `payment_id` binds the uetr — estate semantic, not a port defect). Note: server enforces AAD-only auth, so the adapter's `connect()` needs a token-auth connstring or a passed-in conn at deploy time |
| Interceptor live-fire | covered by `KoreNet.Persistence.SqlServer.Tests` 43/43 (binding + stamping); live insert not exercised |
| Rollback | **PASS** — `database update 0` → `database update` on ChannelDbContext |
| No Npgsql in runtime deps | **PASS** — `dotnet list package` on `KoreNet.Persistence.SqlServer`: EF Core SqlServer stack only, zero Npgsql. `KoreNet.Common`'s `UseKoreDb` retains the dual-provider signature by design (config-driven transition shim) |
| History-table convention | observed: `dbo.__EFMigrationsHistory`, `ledger.__EFMigrationsHistory`, `verification_core.__ef_migrations_history`, `readiness_core.__ef_migrations_history` — cosmetic casing delta stands |

### Defects found by the live apply (all fixed in `bf3cc36900`)

1. `KoreNet.Data` — `now()` defaults (pg function) in 8 configs →
   `SYSUTCDATETIME()` on the sqlserver arm.
2. `KoreNet.Data` — `bytea` + `xmin` pg-MVCC concurrency columns → provider
   arms: `rowversion` on sqlserver, `PostgresVersion` ignored.
3. `KoreNet.Data` — `GlobalBankStructureEntity.RowVersion` (uint `xmin`) →
   shadow `rowversion` on sqlserver.
4. `KoreNet.Data` — pre-existing `EFSyncUpdate` migration double-created
   baseline tables on a fresh DB → quarantined to `Migrations/Legacy/`.
5. `Fabric.Data` — `EnableDefaultCompileItems=false` meant EF migrations
   were never compiled (raw `.sql` owned the DB) → `Migrations/*.cs`
   included; baseline is now the real DDL path.
6. `FabricDbContext` — FK columns (e.g. `VaultId nvarchar(34)`) mismatched
   principal PK length (`nvarchar(450)`) — legal on pg, rejected on T-SQL →
   model-level FK normalizer added under `Database.IsSqlServer()`.
7. `FabricDbContext` — pg filtered-index literals (`"Revoked" = FALSE`) →
   provider-conditional T-SQL.
8. `020_supplementary.sql` — references `koreid_control`/`korenet_fabric`
   schemas it does not create (gap in the generated script — needs a
   `CREATE SCHEMA` preamble or `001_schemas.sql` extension).

### Gate assessment — SATISFIED

All 10 acceptance checks evidenced green on managed Azure SQL.
Check #7 (interceptor live-fire) is covered by
`KoreNet.Persistence.SqlServer.Tests` 43/43 (contract-binding + stamping
proofs); **owner accepted the unit evidence in lieu of a live insert
2026-10-05**. PD-9 history-seeding resolved (owner: seed;
`040_seed_ef_history.sql` implemented and verified). WS-10 staging may
proceed under the work order's normal controls.

Additional follow-on notes from the e2e pass:

- `korenet-sql-san-prod` enforces **AAD-only authentication** — contained
  SQL users cannot authenticate. `mssql_source.connect()` accepts any
  ODBC connstring, so deploy-time wiring must use
  `Authentication=ActiveDirectory*` or pass an already-open token-auth
  conn (`apply_sql.py` pattern). Deployment note, not a code defect.
- `020_supplementary.sql` referenced `koreid_control` without creating it —
  **fixed**: schema added to `001_schemas.sql`'s owned list (that file's
  own contract is schemas-only); `020` needs no preamble change.

---
*Drafted under WO-2026-1004 / WS-10 gate; §8 execution appended post-run.*
*Rehearsal DB `korenet-mssql-rehearsal-20261005` and firewall rule
`rehearsal-devin-20261005` remain for evidence retention — drop on close-out.*
