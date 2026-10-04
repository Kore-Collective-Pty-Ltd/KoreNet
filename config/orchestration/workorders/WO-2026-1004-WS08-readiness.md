# WO-2026-1004 — WS-08 EF Migrations Parity: Readiness Assessment

**Status:** Report-only, shadow mode. Read-only assessment — no code or schema changes made.
**Branch:** `feat/mssql-fabric-sor-flip` · **Assessed:** src/modules + src/ persistence surface.
**Authority:** PD-1 owner decision — MSSQL-only is the sanctioned persistence target.

---

## 1. DbContext inventory

### 1.1 `src/modules/` — 13 EF DbContexts (all Npgsql-generated migrations today)

| # | DbContext | Project (Infrastructure) | Target schema | Design-time factory | Existing Migrations/ | Provider of existing migrations |
|---|---|---|---|---|---|---|
| 1 | `ApprovalsDbContext` | KoreNet.Approvals.Infrastructure | default (public → `dbo` under MSSQL) | `DesignTimeApprovalsDbContextFactory` — `UseKoreDb`, no provider arms | ProductionSync + ModelSnapshot | Npgsql |
| 2 | `BankservDbContext` | KoreNet.Bankserv.SA.Infrastructure | default | `DesignTimeBankservDbContextFactory` — `UseKoreDb`, no arms | ProductionSync + ModelSnapshot | Npgsql |
| 3 | `CasesDbContext` | KoreNet.Cases.Infrastructure | default | `DesignTimeCasesDbContextFactory` — `UseKoreDb`, no arms | ProductionSync + **PendingModelSync** + ModelSnapshot | Npgsql |
| 4 | `ChannelDbContext` | KoreNet.Channel.SA.Infrastructure | default | `DesignTimeChannelDbContextFactory` — `UseKoreDb`, no arms | ProductionSync + ModelSnapshot | Npgsql |
| 5 | `ClearingDbContext` | KoreNet.Clearing.SA.Infrastructure | default | `DesignTimeClearingDbContextFactory` — `UseKoreDb`, no arms | ProductionSync + ModelSnapshot | Npgsql |
| 6 | `ComplianceDbContext` | KoreNet.Compliance.SA.Infrastructure | default | `DesignTimeComplianceDbContextFactory` — `UseKoreDb`, no arms | ProductionSync + **PendingModelSync** + ModelSnapshot | Npgsql |
| 7 | `GLControlDbContext` | KoreNet.GLControl.SA.Infrastructure | default | `DesignTimeGLControlDbContextFactory` — `UseKoreDb`, no arms | ProductionSync + **PendingModelSync** + ModelSnapshot | Npgsql |
| 8 | `GenesisDbContext` | KoreNet.GenesisFinalization.Infrastructure | per-entity `ToTable(x, "genesis_core"/"genesis_finalization"/...)`; history `genesis_core` | `DesignTimeGenesisDbContextFactory` — `UseKoreDb` hardcoded PG literal, **no cfg, no sqlserver arm** | InitialGenesisFinalization + ModelSnapshot | Npgsql |
| 9 | `PaymentsSADbContext` | KoreNet.Payments.SA.Infrastructure | `HasDefaultSchema("payments_sa")`; history `payments_sa` | `DesignTimePaymentsSADbContextFactory` — `UseKoreDb`, no arms (DI has both) | ProductionSync + ModelSnapshot + orphan `Persistence/Migrations/*.sql` | Npgsql |
| 10 | `VerificationDbContext` | KoreNet.PostGenesisVerification.Infrastructure | per-entity `ToTable(x, "verification_core")`; history `verification_core` | `DesignTimeVerificationDbContextFactory` — **npgsql + sqlserver arms present** | InitialPostGenesisVerification + **PendingModelSync** + ModelSnapshot | Npgsql |
| 11 | `ReadinessDbContext` | KoreNet.PreGenesisReadiness.Infrastructure | per-entity `ToTable(x, "readiness_core")`; history `readiness_core` | `DesignTimeReadinessDbContextFactory` — **npgsql + sqlserver arms present** | InitialPreGenesisReadiness + **PendingModelSync** + ModelSnapshot | Npgsql |
| 12 | `TreasuryDbContext` | KoreNet.Treasury.SA.Infrastructure | default | `DesignTimeTreasuryDbContextFactory` — `UseKoreDb`, no arms | ProductionSync + **PendingModelSync** + ModelSnapshot | Npgsql |
| 13 | `VisibilityEngineDbContext` | KoreNet.VisibilityEngine.SA.Infrastructure | default | `DesignTimeVisibilityEngineDbContextFactory` — `UseKoreDb`, no arms | ProductionSync + ModelSnapshot | Npgsql |

Notes:
- `KoreNet.Sentinel.SA` and `KoreNet.Runbooks.Abstractions` under `src/modules/` contain **no DbContext and no Infrastructure project** — nothing to migrate. WS-07's "14+ consumers" includes modules with no EF surface; effective EF context count in modules is **13**.
- Provider evidence: every module migration/snapshot carries `NpgsqlValueGenerationStrategy` / `UseIdentityByDefaultColumns` and `jsonb` column types (GenesisFinalization has 35 hits; PaymentsSA 18). No SqlServer-annotated migration exists in any module today.
- Several contexts have a `20260403*_PendingModelSync_<Ctx>` migration — model drift already captured in the Npgsql set; a SqlServer baseline regen folds this in automatically.

### 1.2 `src/` (non-module) — 3 EF DbContexts

| DbContext | Project | Target schema(s) | Design-time factory | Existing Migrations/ | Provider |
|---|---|---|---|---|---|
| `KoreNetSqlDbContext` | KoreNet.AzureSql | `settlement`, `payments`, `reconciliation`, `ledger`, `evidence`, `krpt`, `certification` | `KoreNetSqlDbContextFactory` — `UseSqlServer`, history `__EFMigrationsHistory` | 6 migrations + ModelSnapshot | **SqlServer — the reference implementation** |
| `KoreNetLedgerDbContext` | KoreNet.Data | `ledger`; history `__EFMigrationsHistory`/`ledger` (both arms in factory) | `DesignTimeKoreNetLedgerDbContextFactory` — `UseKoreDb`, both arms | **MIXED** — see §4.2 | SqlServer + one Npgsql-polluted file |
| `CorrespondentDbContext` | KoreNet.Correspondent.Infrastructure | default | `DesignTimeCorrespondentDbContextFactory` — `UseKoreDb`, no arms | InitialCorrespondent + ModelSnapshot | Npgsql (`uuid`, `timestamptz`, `text`) |

### 1.3 Not EF-owned (excluded)

| Surface | Why excluded |
|---|---|
| `src/Integrations/Currencycloud.KoreNet/…/Migrations/20260220_InitialCurrencycloudSchema.cs` | SqlServer-typed EF `Migration` class but **no DbContext** in the project — orphaned/standalone, cannot be applied via `dotnet ef`. Track separately. |
| `executor_persistence.*` (runs, artifacts, migrations, operation_claims, schema_version, evidence_exports, historical_evidence) | **No EF entity exists.** `executor_persistence.runs` is only read via raw SQL by `SqlServerKrptVersionDeployedReceiptSource` / `PostgresKrptVersionDeployedReceiptSource` (`FROM executor_persistence.runs`). DDL is owned by `db/azure-sql/010_consolidated.sql` (spec-generated, existence-guarded) and `db/migration-specs/consolidated.spec.json`. Do **not** fold into a DbContext. |
| Repo-root projects (`KoreNet.API`, `Fabric.Data`, Sentinel/KoreVault/KoreCard modules, etc.) | Outside WS-08's stated `src/` + `src/modules` scope; they consume the same `UseKoreDb` shim and will need a follow-on sweep — flag to orchestrator. |

---

## 2. Migration generation prerequisites (per context)

Shared prerequisites — **already satisfied**:
- `Microsoft.EntityFrameworkCore.SqlServer` 10.0.3 resolves transitively via `KoreNet.Common` (which every Infrastructure project references) — scaffolding works without csproj edits. `Npgsql.EntityFrameworkCore.PostgreSQL` 10.0.0 remains alongside; both providers coexist at design time.
- Every design-time factory already routes through `KoreDb.UseKoreDb(...)` — provider is selected by `KORENET_DB_PROVIDER` / `KORE_DB_PROVIDER` / `FABRIC_DB_PROVIDER` env (or `KoreDb:Provider` config). Set provider=sqlserver + `KORENET_SQL_CONNECTION_STRING` to scaffold.
- `Microsoft.EntityFrameworkCore.Design` is referenced by every Infrastructure project.

Per-context gaps:

| Context | Prereq gap |
|---|---|
| Approvals, Bankserv, Cases, Channel, Clearing, Compliance, GLControl, Treasury, VisibilityEngine | Factory passes no provider arms — fine for scaffolding; history table will default to `[dbo].[__EFMigrationsHistory]` on both providers (consistent, but confirm desired vs per-schema history). |
| `GenesisDbContext` | **Factory hardcodes a PG literal and passes no `IConfiguration` and no `sqlserver:` arm.** Under provider=sqlserver the connection resolves only from env, and migrations history lands in `dbo` instead of `genesis_core` (runtime DI sets `genesis_core` for both providers). Fix factory before scaffolding. |
| `PaymentsSADbContext` | Factory has no arms; runtime DI sets both. Scaffold unaffected. But see §4.1 — `payments_sa` DDL dual-ownership must be resolved before applying (not before generating). |
| `KoreNetLedgerDbContext` | Factory already dual-arm — OK. Must first clean the mixed-provider Migrations folder (§4.2). |
| `CorrespondentDbContext` | No gaps beyond retarget. |
| All 13 module contexts | **WS-07 dependency:** entity classes inherit `BaseEntity`/`ITenantEntity` from `KoreNet.Persistence.Postgres.Abstractions` (Approvals.Core ×4, Bankserv ×6, GenesisFinalization ×17, Payments.SA ×11, etc.), contexts call `ApplySnakeCaseNaming()` (Postgres convention; SqlServer substrate ships `ApplySqlServerNaming`), and `PaymentsSADbContext` binds `KoreNet.Persistence.Postgres.Configuration.{OutboxMessage,IdempotencyRecord}Configuration`. SqlServer equivalents exist in `src/KoreNet.Persistence.SqlServer/{Abstractions,Configuration,Conventions}` — migrations must be scaffolded **after** the consumer retarget or they will snapshot Postgres-substrate mappings. |

---

## 3. Established SqlServer migration style (KoreNet.AzureSql — follow this)

From `src/KoreNet.AzureSql/Migrations` + `KoreNetSqlDbContext.cs`:

- Naming: `yyyyMMddHHmmss_DescriptiveName` EF timestamps, `Designer.cs` + `ModelSnapshot` per set.
- Schemas: one snake_case schema per domain (`settlement`, `payments`, `reconciliation`, `ledger`, `evidence`, `krpt`, `certification`); each migration opens with `migrationBuilder.EnsureSchema(name: …)` per schema.
- Physical names stay snake_case — `SqlServerDbContextBase` + `ApplySqlServerNaming()` keep parity with the Postgres estate and the raw-SQL KRPT stores that address names verbatim.
- Types: `uniqueidentifier` PKs (`NEWSEQUENTIALID()` or explicit), `nvarchar(n/max)` (jsonb → `nvarchar(max)`), `datetime2`, `decimal(38,8)` money, `.Annotation("SqlServer:Identity", "1, 1")` for int keys.
- Invariants expressed as `t => t.HasCheckConstraint("CK_…", "T-SQL")` in `ToTable(name, schema, t => …)`.
- History table: `__EFMigrationsHistory` (PascalCase constant `KoreNetSqlDbContext.MigrationsHistoryTable`), schema-pinned.
- `db/azure-sql/001_schemas.sql` owns CREATE SCHEMA only; table DDL is EF's — *except* the spec-generated `010_consolidated.sql` (see §4.1).

**Style deltas to standardize before regen:** modules use lowercase `__ef_migrations_history`; AzureSql/KoreNet.Data use `__EFMigrationsHistory`. Pick one (recommend AzureSql's `__EFMigrationsHistory`) — it affects re-baselining.

---

## 4. Conflicts & risks

### 4.1 HIGH — `payments_sa` dual DDL ownership
`PaymentsSADbContext`'s Npgsql migration owns `payments_sa.{transactions, clearing_confirmations, compliance_events, visibility_state_log, outbox_messages, idempotency_keys}`. **But** `db/azure-sql/010_consolidated.sql` (generated from `db/migration-specs/consolidated.spec.json`) already creates the same tables with `IF OBJECT_ID … IS NULL` guards, and `020_supplementary.sql` adds `UX_idempotency_keys_message_consumer`. The EF model names the same index `ix_idempotency_keys_message_consumer` — **index-name drift already exists**. If a SqlServer EF baseline replays `CREATE TABLE payments_sa.outbox_messages`, it will fail on a spec-deployed database; if skipped, `__EFMigrationsHistory` won't reflect reality. **Decision needed:** designate one DDL authority for `payments_sa` (recommend: EF migrations for EF-modeled tables; remove those tables from the spec/consolidated output, or baseline-seed `__EFMigrationsHistory` and mark the migration `--no-build`-applied). This is the same §0.8 defect class 001_schemas.sql warns about — hand-SQL and EF claiming the same objects under incompatible idempotency models.

### 4.2 HIGH — `KoreNet.Data/Migrations` mixes providers in one set
Root `Migrations/` contains SqlServer-typed `20260215021104_EFSyncUpdate` + **Npgsql-typed** `20260307010000_AddGlobalBankStructures` (`uuid`, `gen_random_uuid()`, `timestamptz`) + a SqlServer-typed ModelSnapshot. The `PostgreSql/` subfolder correctly holds the Npgsql baseline + snapshot. `AddGlobalBankStructures` is misplaced — it will emit `CREATE TABLE … uuid` against SQL Server and fail. Quarantine it to `Migrations/PostgreSql/` before any further SqlServer scaffolding here.

### 4.3 MEDIUM — Npgsql migration quarantine required everywhere
EF cannot interleave providers in one migration set (snapshot annotations conflict: `NpgsqlValueGenerationStrategy` vs `SqlServer:Identity`). All 13 module `Migrations/` folders are pure-Npgsql. Options: (a) move to `Migrations/PostgreSql/` per the `KoreNet.Data` precedent and scaffold a fresh `SqlServerBaseline`; or (b) delete and regenerate (loses PG applyability — wrong while dual-run/shadow persists). **Recommend (a).**

### 4.4 MEDIUM — `GenesisDbContext` design-time factory defect
§2 table — hardcoded PG literal, no cfg, no sqlserver arm → wrong history schema + no conn-string resolution under MSSQL.

### 4.5 LOW — Substrate entity ownership is per-consumer, not shared
`OutboxMessage` / `IdempotencyRecord` are EF-modeled **only inside `PaymentsSADbContext`** (payments_sa schema). No other module context declares them; no shared/schema-owned context exists. The `KoreNet.Persistence.SqlServer.Configuration.*` classes are ready for the same per-consumer pattern — **no new shared context needed**, provided §4.1 is resolved. `executor_persistence.runs` remains script-owned (not EF).

### 4.6 LOW — Orphan artifacts
- `src/modules/KoreNet.Payments.SA/…/Persistence/Migrations/20260217_AddUipColumnAndBeneficiaryIndexes.sql` — hand SQL outside EF's folder; Npgsql-dialect (`::uuid` casts etc.) — needs T-SQL port or retirement.
- Currencycloud SqlServer-typed migration with no DbContext (§1.3).
- Root `KoreNet.Persistence.Postgres/` + `korenet-fresh/KoreNet.Persistence.Postgres/` duplicates — WS-10 targets; two copies exist.

### 4.7 INFO — Schema surface
`010_consolidated.sql` pre-creates all target schemas (`payments_sa`, `executor_persistence`, `genesis_core`, `verification_core`, `readiness_core`, …) — `EnsureSchema` in regenerated migrations stays idempotent; no conflict.

---

## 5. Recommended sequencing

1. **WS-07 retarget lands first** (parallel worker): csproj → `KoreNet.Persistence.SqlServer`, usings → `…SqlServer.{Abstractions,Configuration,Conventions}`, `ApplySnakeCaseNaming` → `ApplySqlServerNaming`, DI → `AddKoreNetSqlServer<TContext>` or keep `UseKoreDb` (both viable — UseKoreDb already dual-binds).
2. **Quarantine Npgsql migrations** → `Migrations/PostgreSql/` per context (KoreNet.Data precedent); move `KoreNet.Data`'s stray `AddGlobalBankStructures` there too.
3. **Fix `DesignTimeGenesisDbContextFactory`** (pass cfg + sqlserver arm, `genesis_core` history).
4. **Resolve §4.1 DDL authority** for `payments_sa` (owner decision — EF-authoritative vs spec-authoritative) before applying, though generation can proceed.
5. **Scaffold per context:** `KORE_DB_PROVIDER=sqlserver` + `KORENET_SQL_CONNECTION_STRING` → `dotnet ef migrations add SqlServerBaseline` per §1 table; verify `SqlServer:Identity`/`nvarchar(max)`/`datetime2` + `EnsureSchema` + `__EFMigrationsHistory` convention.
6. **Correspondent + KoreNet.Data** last (non-module, lower risk).
7. **Evidence pack** for WS-08 acceptance: per-context snapshot diffs showing zero Npgsql annotations.

## 6. WS-10 gating flag

`k8s/postgresql/` manifests + `k8s/storage/postgresql-pvc.yaml` and the root `KoreNet.Persistence.Postgres` duplicate **remain gated**. Per the work order's own deprecation condition ("only if MSSQL persistence replaces it"), WS-10 stays blocked until BOTH (a) this WS-08 evidence — SqlServer migration sets + snapshots for all 16 affected contexts — and (b) WS-07 consumer-retarget compile evidence exist. Recommend WS-10 acceptance require the §4.1 payments_sa authority decision recorded alongside.

---
*Generated by worker under WO-2026-1004 / WS-08. Shadow mode — no mutations performed.*
