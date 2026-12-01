# CRM SQL Server Mapping Review

Owner review pack for binding the CRM portal's SQL Server catalog to production.
Every mapping below is backed by repository or production evidence. Columns that
have no production source return `NULL`; no value, identifier or type is invented.

## Evidence

| Source | Detail |
|---|---|
| Canonical schema map | `KoreNet.Common/Persistence/KoreDb.SchemaMap.g.cs`: `korenet_crm.public -> crm`, `korenet_fabric.public -> fabric` |
| Production metadata | Read-only `sys.*` SELECT on `korenet-sql-san-prod` / `KoreNetProd` (Entra token, `DB_NAME()` verified), 2026-10-12. Snapshot SHA-256 `55bab8f17c581fd0d2fbeec95888a4db1491263e1d828e4589cceb10b3adf933` |
| Production objects | 47 tables in schema `crm` (EF-created 2026-10-03, 74,794 rows total); **no** `dbo.crm_*` objects; `dbo.ncd_issuances` is a synonym of `fabric.ncd_issuances`; collation `SQL_Latin1_General_CP1_CI_AS`; no foreign keys; no unique key on `crm_payments.payment_ref` |
| Production wiring | `default/korenet-secrets` has **no** `KORENET_CRM_SQL_CONNECTION_STRING` key; live `crm-portal` still reads `KORENET_CRM_PG_CONNECTION_STRING` (key names inspected only) |
| Contract vs production | 41/41 tables present; 71 columns missing (3 tables); 80 `datetimeoffset(6)` contract columns are `datetime2` in production; `numeric`/`decimal` and `integer`/`int` are equivalent |
| Plan compilation | All 422 plans executed (rolled back) against a LocalDB clone of the production `crm` shape: 4 fail before migration 002, 3 after (all `crm_pnr_go_live_state`, D4) |

The PostgreSQL source (`korenetprog`) has Entra authentication disabled, so source
row-count parity was not measured; doing so needs an approved credential path.

## Implemented mappings

| ID | Route / plan | Legacy | SQL Server mapping | Basis | Confidence |
|---|---|---|---|---|---|
| D1 | All 422 main plans | `dbo.crm_*` | `crm.crm_*` (table identifier holes render `[crm].[table]`) | Canonical map + production objects | High |
| M1 | `generate_black_screens` / `CRM_5021` | `crm_instruments.issue_date` | `CAST(NULL AS date) AS issue_date` | Column absent in source contract and production; route never sends it to the NCD portal, only echoes it in error bodies | High |
| M2 | `get_payroll_run_detail` / `CRM_8081` | PG `DISTINCT ON`, `\|\|`, `NULLS LAST`, f-string filter | `ROW_NUMBER()` latest dispatch; `+` concatenation; explicit NULL ordering; legacy filter bound as nullable third parameter | Refusal was a template parse failure, not a schema gap; all columns exist in production | High |
| M3 | `api_onekore_entity_summary` / `CRM_20601` | `crm_institutions.swift_bic`, `tier` | `bic AS swift_bic`, `CAST(NULL AS nvarchar(max)) AS tier`; `ILIKE` -> `LOWER() LIKE LOWER()` | `crm_institutions` has `bic`, no `tier`, in both the PG contract and production | High for `swift_bic`; `tier` unknown |
| M4 | `api_sync_full_registry` / `CRM_20905` | `public.ncd_issuances.is_archived` | `fabric.ncd_issuances`; `RTRIM(isin)`; `CAST(NULL AS bit) AS is_archived` | Canonical fabric map + production synonym; column absent; `isin` is `nchar(12)` (padding removed for de-duplication) | High; archive flag unknown |
| F1 | `create_payroll_employee` / `CRM_6461`, `backfill_payroll_benefits_and_cards` / `CRM_7963` | `'Initial $5,000,000 USD ...'` literal | Literal restored exactly, emitted as `'Initial $' + '5,000,000 ...'` | Porting defect: `$5` inside a literal had become a bind marker, so both statements failed at runtime | High |

Behavioural notes: SQL Server's case-insensitive collation makes `LIKE` in M2
case-insensitive (PostgreSQL `LIKE` is case-sensitive). M2's tie-break on equal
`created_at` uses `uniqueidentifier` ordering, which differs from PostgreSQL UUID
ordering.

## Owner decisions required

| ID | Decision | Options | Recommendation |
|---|---|---|---|
| D2 | **Approved 2026-10-12 (option B), implemented.** 80+ production timestamp columns are `datetime2(6)` holding UTC | Validator accepts `datetime2` with scale >= 6 where the contract says `datetimeoffset(6)`; main pool returns naive values as UTC; every pool binds timezone-aware parameters as the same UTC instant (pyodbc otherwise drops the offset and stores local clock time). UTC evidence: max `crm_instruments.updated_at` 14:22:14 vs table modify 14:21:55 UTC | Done. Validator simulated on production metadata: PASS once 002, D4 and the version table are in place |
| D3 | 67 contract columns missing from production (`crm_card_fund_settlements` 5, `crm_enterprise_sovereign_ncd` 62) | Apply prepared `migrations/002_crm_prod_alignment.sql` (additive, NULLable, idempotent) then backfill those columns from PostgreSQL | Approve 002 via a CRM migration runbook; backfill needs source access; apply 004 (D4) after it in the same runbook |
| D4 | **Approved 2026-10-12 (option A), implemented.** CRM PNR go-live anchor moved to CRM-owned `crm.crm_pnr_go_live_anchor` | Logical contract name kept; `main_schema.PHYSICAL_TABLES` maps it for the validator, catalog (`CRM_7558`/`7591`/`7607`), startup probe, 001 DDL and parity tool. Prepared `migrations/004_crm_pnr_go_live_anchor.sql` (refuses without 002, creates only the anchor, stamps `crm-main-sqlserver-v1`). Legacy `crm.crm_pnr_go_live_state` is never read or altered | Verified on a production-shaped LocalDB clone: validator PASS, PNR PUT/GET round-trip, legacy row unchanged, 002/004 idempotent. The anchor row arrives via the D8 cutover re-sync or the next PNR state change |
| D5 | `api_onekore_sync_payments` / `CRM_20744` remains refused | Identity: upstream id -> `payment_ref` (needs a unique key; `nvarchar(max)` cannot be indexed) or `uetr`. Beneficiary: resolve `beneficiary_id`/`beneficiary_ref` to `crm_beneficiaries.id`, skip and report unresolved (column is NOT NULL). `reference` -> `narrative` or `uetr`. `payment_date` -> `value_date` or `settlement_date`. `notes` has no column. Amount must be exact `Decimal` (route currently uses `float`). Conflict policy: status only, or status and amount | Do not enable until each target is chosen; recommended conflict policy is status-only with amount mismatches raised as exceptions |
| D6 | M3 table choice | Keep `crm_institutions` (implemented, 16 rows) or use `crm_bank_entities`, which has real `swift_bic` and `tier` (119 rows) | Confirm which registry the OneKore summary should show |
| D7 | M1 / M4 unknowns | Keep `NULL`, or derive `is_archived` from `status` with an approved status list | Keep `NULL` unless you supply the rule |
| D8 | **Measured 2026-10-12 09:10 UTC (option b: one-off read-only in-cluster job).** PostgreSQL `korenet_crm.public` vs SQL `KoreNetProd.crm`, all 41 contract tables, 71,770 vs 71,689 rows | 32 tables identical. Delta: 81 rows only in PostgreSQL (`crm_employee_benefits` 52, `crm_emergency_payroll_cases` 16, `crm_beneficiaries` 8, `crm_card_loads` 2, `crm_schema_migrations` 2); timestamp-only differences in `crm_instruments.updated_at` (3,167 rows: PostgreSQL bulk-touched ~4.1 h after the snapshot; 3 rows SQL-newer, data identical) and `crm_schema_migrations.applied_at` (161 rows re-stamped 7-8.5 days later); 0 rows only in SQL; no duplicate keys. The 67 columns missing in SQL are also absent in PostgreSQL (no backfill). PostgreSQL `crm_pnr_go_live_state` is the legacy shape too, so the D4 anchor starts empty | Final re-sync via `RB-CRM-SQL-CUTOVER-RESYNC-001` (delta plan hash pinned at dry run, single SQL transaction, re-verified) under a CRM write freeze. Evidence: job image `crm-parity@sha256:825c14bf...`, report kept with the session evidence |
| D10 | Adapter authentication for D9 | `sqlserver_store.Pool` uses an Entra access token only for `*.database.windows.net` DSNs with no `PWD`/`Password`/`Authentication`/`Trusted_Connection`; token from `DefaultAzureCredential` (interactive browser excluded), cached until 5 minutes before expiry; credential failure raises before any connection is opened. Unit-tested in `tests/test_sqlserver_store.py` | Confirm the production DSN carries no password or `Authentication=` key so Workload Identity is used; live token acquisition in-cluster is still unverified until D9 is provisioned |
| D9 | **Applied 2026-10-12.** Connection binding | `KORENET_CRM_SQL_CONNECTION_STRING` added to `default/korenet-secrets` (server and database only, no credential; ODBC 18, encrypted). No grant needed: CRM service account `korenet-deploy` maps to `korenet-fleet-wi-04`, already a `KoreNetProd` user with `db_datareader`/`db_datawriter`/`db_ddladmin`. Server is Entra-only; AKS egress IPs are allowed | Inert until rollout (live image predates the key; no reloader). Least-privilege follow-up: that identity is shared and has database-wide DDL; consider a dedicated CRM identity scoped to `crm` |

## Release position

The candidate is verified for packaging and SQL compilation, but **not**
deployable to production: until migrations 002 and 004 are applied (D3) and D8
parity is evidenced, the SQL-mode portal fails closed at startup (schema
validator) or would serve a stale snapshot. D2, D4 and D9 are done.
Low risk noted: production `crm_instruments.kbond_token_address` is
`nvarchar(64)` (contract: unbounded). Production
cutover order: decisions -> 002 + D4 migration and backfill (runbook) -> identity
and secret (gated) -> parity evidence -> scoped rollout runbook with confirmation
phrase, signed approval and fresh PNR preflight.

## Current candidate

Source commit `3e78a3d952` (D2 + D4), ACR build `df8kn`:

```text
korenetsacr.azurecr.io/crm-portal@sha256:fe0de83f72b6c4771f504a2eb1c65d9131cebc162daeba74d85dd002e26cf708
```

Smoke `df8kp` passed (UID 1001, read-only root filesystem, no network): 422 plans,
only `CRM_20744` refused, no `dbo.`/`$<digit>`/legacy PNR table references, anchor
plans bound to `crm.crm_pnr_go_live_anchor`, UTC parameter binding, main pool UTC
reads, application syntax. Not started against a database. Rollback image for any
rollout: `crm-portal@sha256:a1f882f1e6199e0c913406cf6c06d3236f9345030fd99354e5d66b97b833ca6e`.

## Cutover prerequisites prepared (2026-10-12)

| Item | Artifact | State |
|---|---|---|
| Schema migrations 002 + 004 | `RB-CRM-SQL-SCHEMA-ALIGN-001` (script, spec, executor registration, LocalDB tests) | Committed; needs executor image rollout |
| PostgreSQL -> SQL delta re-sync | `RB-CRM-SQL-CUTOVER-RESYNC-001` | In progress |
| Executor database rights | `migrations/grants/crm_executor_grants.sql` / `..._revoke.sql` for `uami-mcp-eventbus-korenet-prod` (currently a user with no roles): SELECT/INSERT/UPDATE + ALTER on `crm` + CREATE TABLE; no DELETE, nothing outside `crm` (verified on LocalDB) | **Owner approval required (RBAC scope)**; revoke after cutover |
| Executor rollout | `.github/workflows/runbook-executor-bootstrap-rollout.yml` with phrase for `RB-PHASE0-EXECUTOR-BRINGUP-001` | Gated; new image required for the two runbooks |
## Security finding (2026-10-12)

`default/korenet-secrets` carries a `kubectl.kubernetes.io/last-applied-configuration`
annotation containing the full secret data, including at least one PostgreSQL
password, readable by anyone allowed to read Secret metadata. Recommended:
rotate the affected credentials, remove the annotation, and move these values to
Key Vault with the CSI driver. No value is recorded here.

Update 2026-10-12: the annotation was removed from `default/korenet-secrets`
(all 252 values byte-identical). A dry-run sweep (`Scripts/secret_last_applied_sweep.py`)
finds the same exposure on 401 more Secrets (50 in system namespaces, 87 Helm-labelled,
5 Argo-tracked; 346 sweepable). Sweeping them needs owner approval per namespace.
Rotation plan for the exposed PostgreSQL admin credential: (1) inventory consumers by
key name; (2) move consumers to Entra (passwordless) or a per-service role; (3) rotate the
admin password via Key Vault; (4) resync aliases with `RB-KORENET-MANAGED-DB-SECRET-SYNC-001`
and restart consumers in waves; (5) verify, then revoke the old credential. Gated: affects
every service on `korenetprog` including the live CRM.
