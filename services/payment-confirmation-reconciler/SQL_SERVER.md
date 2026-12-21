# SQL Server Source Contract

`pcr/pg_source.py`, `PgSources`, `_pg_query_sync`, and the settings field
`pg_connection_string` retain Python compatibility names only. No PostgreSQL
driver or PostgreSQL environment key activates the database path.

Set `SQL_CONNECTION_STRING` (preferred) or `KORENET_SQL_CONNECTION_STRING` to an
ODBC string with an explicit server and database. Driver 18, encryption,
certificate validation and `ApplicationIntent=ReadOnly` are enforced. Braced
values are preserved; duplicate, PostgreSQL and unsafe TLS options are rejected.
The manifest references `korenet-secrets/KORENET_SQL_CONNECTION_STRING`; secret
provisioning and deployment are external gates and were not performed here.

| Original source | SQL Server source | Required fields |
| --- | --- | --- |
| `public.settlement_transactions` | `dbo.settlement_transactions` | uetr, payment_id, amount, currency, bank_swift, created_at, settled_at, settlement_reference, settlement_status, status |
| `payments_sa.transactions` | `payments_sa.transactions` | uetr, kore_id, amount, currency, creditor_swift_bic, created_at, settlement_reference |

These tables belong to upstream services. This lane does not create empty
replacement evidence tables or invent confirmations. Source labels beginning
`pg.` are retained as stable evidence identifiers, not claims about the driver.
The static rerunnable preflight in `schema/V001__source_contract.sql` checks the
required columns and requires exact integer, decimal or text financial types. Apply it only in an
authorized isolated rehearsal before deployment; it has not been run here.

Queries are static SELECTs with positional parameters, TOP limits capped at 500,
UTC time comparisons, and OPENJSON for a bound BIC list. OPENJSON requires SQL
Server 2016+ and database compatibility level 130+. Amounts are returned as exact
decimal/string values without floating conversion. No cast, rounding or money
normalization is performed. Preserve original source precision/scale, identifiers,
timestamps and nulls during upstream migration; verify UTC date semantics.

A nonblank bank reference different from the requested UETR and a nonblank BIC
are required for evidence; mismatched UETRs are rejected in the adapter. Query
failure returns no evidence, never a confirmation. Existing engine classification,
event idempotency and HTTP-first source priority remain unchanged.

SQL Server has no PostgreSQL READ ONLY transaction equivalent. Rollback and
ApplicationIntent are not permission boundaries: provision a tenant-scoped,
SELECT-only principal (including restricted public-role access). No tenant column
exists in this source interface; cross-tenant shared-database use requires an
upstream reviewed isolation contract. Verify grants, upstream schema/data migration,
ODBC image build, SQL execution and query plans before enabling the SQL source.

Offline lane validation: all 100 service unit tests passed, with external SQL,
Service Bus and SWIFT settings removed and the development GBCC snapshot
replaced by an empty test double. All three query contracts parsed as T-SQL;
manifest YAML parsed successfully. These checks do not attest SQL Server grants,
server execution, data migration, isolation or container build readiness.