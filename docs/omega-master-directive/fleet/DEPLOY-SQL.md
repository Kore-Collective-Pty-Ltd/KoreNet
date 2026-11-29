# DEPLOY-SQL — Wave-26 Fabric.Data migrations (PayLocksX + On/Off-Ramp quotes)

Date: 2026-11-27 (UTC) · Operator: deploy agent · Authority: owner-instructed deploy

## Database identified

- **Engine:** Azure SQL Database (not PostgreSQL, not self-hosted SQL).
- **Server:** `tcp:korenet-sql-san-prod.database.windows.net,1433`
- **Database:** `KoreNetProd`
- **Auth:** Azure AD (`Authentication=Active Directory Default` in-cluster; locally via `az account get-access-token` for `https://database.windows.net` → `SQL_COPT_SS_ACCESS_TOKEN`). Connected as `bryan@korenet.cloud`.
- **Connection path:** `KORENET_SQL_CONNECTION_STRING` env var — the same value `Fabric.Data/DependencyInjection.cs:41` resolves first for `FabricDb`. Established runner: `Scripts/_apply_module_ddl_sqlserver.py` (applies `Fabric.Data/Migrations/SqlServer/*.sql`, idempotent, evidence JSON to `deployments/sovereign_evidence/`).
- **Discovery evidence:** `kubectl get deploy korenet-azuresql-host -n default` carries `KORENET_SQL_CONNECTION_STRING`; pods `fabric-data`, `korenet-fabric-data`, `korenet-azuresql-host` all Running in `default`.

## Pre-checks

- Both target `.sql` files verified idempotent: every `CREATE TABLE` wrapped in `IF OBJECT_ID(...) IS NULL`, every `CREATE INDEX` in `IF NOT EXISTS (sys.indexes ...)`. Additive DDL only — no DROP/ALTER/DML.
- `Fabric.Data/Migrations/` root (non-SqlServer) variants of the wave-26 files are **PostgreSQL dialect** (`CREATE TABLE IF NOT EXISTS`, quoted identifiers, `character varying`) — **not applicable**, correctly skipped. Only `Migrations/SqlServer/` variants were applied.
- Prior convention confirmed: wave-25 SqlServer `.sql` files were applied 2026-10-03 via the same runner (evidence `module-ddl-sqlserver-20261003220219.json` / `...220429.json`). These hand-written `.sql` files are **not** recorded in `dbo.__EFMigrationsHistory` (that table tracks EF migrations only) — no history insert required, consistent with convention.
- Pre-state: none of `PayLockX*`, `onofframp_quotes`, or `AtomicSwap*` tables existed.

## Migrations applied

Applied scoped subset only (per task scope — `20261126000003_AddAtomicSwapStore.sql` intentionally NOT applied):

| File | Statements | Result |
|---|---|---|
| `Fabric.Data/Migrations/SqlServer/20261126000001_AddPayLocksXStore.sql` | 13 (4 tables + 9 indexes) | OK |
| `Fabric.Data/Migrations/SqlServer/20261126000002_AddOnOffRampQuoteStore.sql` | 2 (1 table + 1 index) | OK |

Total: 15 statements, 0 errors, committed per-file. Evidence:
`deployments/sovereign_evidence/module-ddl-sqlserver-wave26-20261127110657.json`
(contains sha256 per file + per-statement labels).

## Verification (sys.tables / sys.indexes on KoreNetProd.dbo)

| Object | Type | Rows |
|---|---|---|
| `dbo.PayLockXLocks` | table | 0 |
| `dbo.PayLockXApprovals` | table | 0 |
| `dbo.PayLockXDisputes` | table | 0 |
| `dbo.PayLockXAuditEvents` | table | 0 |
| `dbo.onofframp_quotes` | table | 0 |

Indexes verified present (10): `IX_PayLockXLocks_{OwnerAddress,BeneficiaryAddress,StatusExpiresAtUtc,LinkedEscrowId}`, `IX_PayLockXApprovals_LockId`, `IX_PayLockXDisputes_{LockId,LockIdStatus}`, `IX_PayLockXAuditEvents_{LockId,TimestampUtc}`, `IX_onofframp_quotes_kind_expires_at`.

Runtime note: `OnOffRamp.Module`'s `SqlOnOffRampQuoteStore` also self-creates `onofframp_quotes` idempotently if missing — migration now makes that a no-op.

## Quest entity mapping (wave-25 check)

- `QuestTrainingAttestationEntity` → `entity.ToTable("QuestTrainingAttestations")` (`Fabric.Data/Data/Configuration/QuestConfigurations.cs:16`).
- Table `dbo.QuestTrainingAttestations` **already exists** (applied with wave-25 batch on 2026-10-03), columns match the entity (`CandidateOperatorId, ScenarioId, ShadowCampaignId, Result, AssertionsJson, ExecutedAtUtc, ValidUntilUtc, FailureReason, Signature, AnchoredAtUtc`), 0 rows. **No migration needed.**

## Blockers / follow-ups

- **`20261126000003_AddAtomicSwapStore.sql` not applied** — out of declared scope. `dbo.AtomicSwapRecords` does not exist; `AtomicSwapController`/`BlockchainAtomicSwapService` queries will fail until it is applied. Recommend a follow-up deploy for that file.
- Deployed pods `paylocksx`, `onofframp`, `korenet-onofframp` (default + korenet ns) were already Running before this migration; no restart performed (DDL is additive; stores are query-time).
- No credentials printed; no data modified beyond DDL.
