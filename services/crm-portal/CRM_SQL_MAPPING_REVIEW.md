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
| D2 | 80 timestamp columns are `datetime2` in production; the CRM contract and startup validator require `datetimeoffset(6)` | A: `ALTER COLUMN ... datetimeoffset(6)` (existing values become `+00:00`; may affect .NET consumers of `crm`). B: accept `datetime2` as UTC in the contract and attach UTC on read | B (smaller blast radius) — needs your approval because it changes the documented timestamp contract |
| D3 | 67 contract columns missing from production (`crm_card_fund_settlements` 5, `crm_enterprise_sovereign_ncd` 62) | Apply prepared `migrations/002_crm_prod_alignment.sql` (additive, NULLable, idempotent) then backfill those columns from PostgreSQL | Approve 002 via a CRM migration runbook; backfill needs source access |
| D4 | `crm.crm_pnr_go_live_state` in production is `id uniqueidentifier, state, kill_switch_armed, armed_by, armed_at, notes, updated_at`; CRM expects `id smallint = 1, go_live_status, correlation_id, source, metadata` (`CRM_7558`, `CRM_7591`, `CRM_7607`) | A: CRM-owned table under a new name. B: add CRM columns to the existing table keyed by a reviewed fixed row. C: CRM reads the PNR state from the PNR module instead of its own table | Decide owner of PNR state first; this is a governance surface |
| D5 | `api_onekore_sync_payments` / `CRM_20744` remains refused | Identity: upstream id -> `payment_ref` (needs a unique key; `nvarchar(max)` cannot be indexed) or `uetr`. Beneficiary: resolve `beneficiary_id`/`beneficiary_ref` to `crm_beneficiaries.id`, skip and report unresolved (column is NOT NULL). `reference` -> `narrative` or `uetr`. `payment_date` -> `value_date` or `settlement_date`. `notes` has no column. Amount must be exact `Decimal` (route currently uses `float`). Conflict policy: status only, or status and amount | Do not enable until each target is chosen; recommended conflict policy is status-only with amount mismatches raised as exceptions |
| D6 | M3 table choice | Keep `crm_institutions` (implemented, 16 rows) or use `crm_bank_entities`, which has real `swift_bic` and `tier` (119 rows) | Confirm which registry the OneKore summary should show |
| D7 | M1 / M4 unknowns | Keep `NULL`, or derive `is_archived` from `status` with an approved status list | Keep `NULL` unless you supply the rule |
| D8 | Data parity and freshness | Production `crm` is a 2026-10-03 snapshot while live CRM still writes PostgreSQL | Delta re-sync plus per-table count and checksum parity before cutover |
| D10 | Adapter authentication for D9 | `sqlserver_store.Pool` uses an Entra access token only for `*.database.windows.net` DSNs with no `PWD`/`Password`/`Authentication`/`Trusted_Connection`; token from `DefaultAzureCredential` (interactive browser excluded), cached until 5 minutes before expiry; credential failure raises before any connection is opened. Unit-tested in `tests/test_sqlserver_store.py` | Confirm the production DSN carries no password or `Authentication=` key so Workload Identity is used; live token acquisition in-cluster is still unverified until D9 is provisioned |
| D9 | Connection binding | Add `KORENET_CRM_SQL_CONNECTION_STRING` (Entra/Workload Identity, no password) for `KoreNetProd`; grant the CRM identity least privilege on `crm` plus SELECT on `fabric.ncd_issuances` | Required for any SQL-mode rollout; RBAC change is gated |

## Release position

The candidate is verified for packaging and SQL compilation, but **not**
deployable to production: with D2, D4, D8 and D9 open, the SQL-mode portal
fails closed at startup (schema validator, missing connection key). Production
cutover order: decisions -> 002 + D4 migration and backfill (runbook) -> identity
and secret (gated) -> parity evidence -> scoped rollout runbook with confirmation
phrase, signed approval and fresh PNR preflight.
