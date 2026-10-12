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
| D3 | 67 contract columns missing from production (`crm_card_fund_settlements` 5, `crm_enterprise_sovereign_ncd` 62) | Apply prepared `migrations/002_crm_prod_alignment.sql` (additive, NULLable, idempotent) then backfill those columns from PostgreSQL | Approve 002 via a CRM migration runbook; backfill needs source access |
| D4 | `crm.crm_pnr_go_live_state` in production is a different, stale design (`id uniqueidentifier, state='Armed', kill_switch_armed=0`, unchanged since 2026-06-09); CRM expects `id smallint = 1, go_live_status, correlation_id, source, metadata` (`CRM_7558`, `CRM_7591`, `CRM_7607`). `KoreOps.PNR.Module` PUTs every state change to this CRM endpoint, and `KrptSystemEmergencyStopAdapter` reports a kill-switch as fully `Stopped` only when that CRM anchor succeeds | A: CRM-owned anchor table under a new name. B: add CRM columns to the existing table. C: CRM proxies PNR reads and stops storing | **Recommend A**: new `crm.crm_pnr_go_live_anchor` with the CRM shape, created by a reviewed migration; leave the legacy table untouched (it carries a `kill_switch_armed` column that must not be mistaken for gate state). B mixes two state models in one row; C would make the anchor PUT either fail or claim anchoring it did not do, degrading every emergency stop to `StoppedDeliveryIncomplete`. The anchor stays a mirror; the PNR module remains authoritative. Kill-switch adjacent, so awaiting your approval |
| D5 | `api_onekore_sync_payments` / `CRM_20744` remains refused | Identity: upstream id -> `payment_ref` (needs a unique key; `nvarchar(max)` cannot be indexed) or `uetr`. Beneficiary: resolve `beneficiary_id`/`beneficiary_ref` to `crm_beneficiaries.id`, skip and report unresolved (column is NOT NULL). `reference` -> `narrative` or `uetr`. `payment_date` -> `value_date` or `settlement_date`. `notes` has no column. Amount must be exact `Decimal` (route currently uses `float`). Conflict policy: status only, or status and amount | Do not enable until each target is chosen; recommended conflict policy is status-only with amount mismatches raised as exceptions |
| D6 | M3 table choice | Keep `crm_institutions` (implemented, 16 rows) or use `crm_bank_entities`, which has real `swift_bic` and `tier` (119 rows) | Confirm which registry the OneKore summary should show |
| D7 | M1 / M4 unknowns | Keep `NULL`, or derive `is_archived` from `status` with an approved status list | Keep `NULL` unless you supply the rule |
| D8 | Data parity and freshness | Production `crm` is a 2026-10-03 snapshot while live CRM still writes PostgreSQL. `tools/crm_parity.py` (read-only both sides) compares counts, key sets and normalized per-row SHA-256 and emits a delta plan; SQL baseline 2026-10-12: 41 tables, 71,690 rows, no duplicate keys | **Blocked on source access**: `korenetprog` accepts passwords only. Choose: (a) enable Entra auth on `korenetprog` and grant a read-only Entra principal on `korenet_crm` (passwordless; tool supports it), or (b) run the tool in-cluster as a one-off job using the existing secret. Final delta re-sync must run under a CRM write freeze via a runbook |
| D10 | Adapter authentication for D9 | `sqlserver_store.Pool` uses an Entra access token only for `*.database.windows.net` DSNs with no `PWD`/`Password`/`Authentication`/`Trusted_Connection`; token from `DefaultAzureCredential` (interactive browser excluded), cached until 5 minutes before expiry; credential failure raises before any connection is opened. Unit-tested in `tests/test_sqlserver_store.py` | Confirm the production DSN carries no password or `Authentication=` key so Workload Identity is used; live token acquisition in-cluster is still unverified until D9 is provisioned |
| D9 | **Applied 2026-10-12.** Connection binding | `KORENET_CRM_SQL_CONNECTION_STRING` added to `default/korenet-secrets` (server and database only, no credential; ODBC 18, encrypted). No grant needed: CRM service account `korenet-deploy` maps to `korenet-fleet-wi-04`, already a `KoreNetProd` user with `db_datareader`/`db_datawriter`/`db_ddladmin`. Server is Entra-only; AKS egress IPs are allowed | Inert until rollout (live image predates the key; no reloader). Least-privilege follow-up: that identity is shared and has database-wide DDL; consider a dedicated CRM identity scoped to `crm` |

## Release position

The candidate is verified for packaging and SQL compilation, but **not**
deployable to production: until D3 (migration 002), D4 and D8 are done, the
SQL-mode portal fails closed at startup (schema validator). D2 and D9 are done.
Low risk noted: production `crm_instruments.kbond_token_address` is
`nvarchar(64)` (contract: unbounded). Production
cutover order: decisions -> 002 + D4 migration and backfill (runbook) -> identity
and secret (gated) -> parity evidence -> scoped rollout runbook with confirmation
phrase, signed approval and fresh PNR preflight.

## Security finding (2026-10-12)

`default/korenet-secrets` carries a `kubectl.kubernetes.io/last-applied-configuration`
annotation containing the full secret data, including at least one PostgreSQL
password, readable by anyone allowed to read Secret metadata. Recommended:
rotate the affected credentials, remove the annotation, and move these values to
Key Vault with the CSI driver. No value is recorded here.
