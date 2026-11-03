# Swift GPI Oracle SQL Server Conversion

This service reads existing bank and settlement evidence. It does not submit
SWIFT messages, write settlement records, or migrate data at startup. Existing
gateway authentication and authorization must remain in place; this change does
not add or remove an authentication policy.

## Connection Configuration

Connection lookup order: `KORENET_SQL_CONNECTION_STRING`,
`SQLSERVER_CONNECTION_STRING`, `ConnectionStrings__KoreNetDb`.
The deployment references only `korenet-secrets/KORENET_SQL_CONNECTION_STRING`.
No secret is created or read by this conversion. A missing setting returns 503.
Legacy PostgreSQL URL, Host, SSL mode, and libpq options are rejected.

ADO.NET `Server`/`Data Source`, `Database`/`Initial Catalog`, `User Id`, and
`Password` settings are normalized to ODBC. Braced values preserve semicolons
and escaped closing braces. `Authentication=ActiveDirectoryMsi` can be supplied
where the deployment supports that identity. No credentials are embedded here.

The adapter requires ODBC Driver 18 for SQL Server and forces `Encrypt=yes`,
`TrustServerCertificate=no`, and `ApplicationIntent=ReadOnly`. Connection and
query timeouts are 15 seconds; autocommit is disabled. **Read intent is not a
permission boundary.** Provision a SELECT-only principal, without inherited
write or procedure-execution privileges, before deployment. Transactions are
closed without a commit; query failures roll back.

## Table Mappings

| PostgreSQL Source | SQL Server Target |
|---|---|
| `settlement.bank_ack` | `settlement.bank_ack` |
| `settlement.inward_confirmations` | `settlement.inward_confirmations` |
| `settlement.settlement_confirmation` | `settlement.settlement_confirmation` |
| `settlement.inward_statement_entries` | `settlement.inward_statement_entries` |
| `railsync.canonical_payment` | `railsync.canonical_payment` |
| public `"EscrowSettlements"` | `dbo.[EscrowSettlements]` |

The target tables must retain the column names consumed in `app.py`, including
the escrow mixed-case names. Preserve decimal precision/scale, timestamps,
identifiers and nullability during the separately owned data migration. Boolean
posting/debit flags are compared to SQL Server bit value `1`. Identifiers are
compared using `CONVERT(nvarchar(max), ...)`, without truncation or parsing the
search key as a UUID. Queries use positional `?` parameters, `TOP`, and
`LOWER(column) LIKE LOWER(?)` in place of PostgreSQL named parameters, `LIMIT`,
casts and `ILIKE`. Case/accent behavior still depends on the target collation
and requires database-side verification.

No schema migration is included: this read consumer contains no owned table
DDL, and the actual shared target schema has not been inspected. Creating
guessed evidence tables would hide an incomplete upstream migration. Missing
tables/columns remain explicit evidence-query errors.

## Evidence Contract

Evidence precedence and the escrow dual-signature/debit status query are
retained. Decimal values are serialized as exact strings, including zero;
unavailable amounts are null instead of a fabricated zero. Consumers must
accept exact decimal strings/null. Full dossier rows also preserve decimals.
Status is never credited merely because a query failed. Failed sources report
`unknown`; successful lower-authority evidence retains earlier errors and
reports `partial`.

Requests carry `X-Correlation-ID` (validated or generated), returned in the
response header and evidence body. Read audit and sanitized query errors are
structured logs without connection strings or raw exception messages. Error
records identify `korenet-infrastructure-errors`; delivery to EventBus/Teams
requires the deployment's log-routing integration and is **not verified here**.
The `/health` endpoint remains liveness only, not a database/bank readiness test.

## Local Validation

Run `python -m pytest services/swift-gpi-oracle/tests/test_swift_gpi_oracle.py
--confcutdir=services/swift-gpi-oracle -p no:cacheprovider` with pytest and PyYAML.
Tests use fake database and HTTP dependencies and make no bank submissions.
The container installs `pyodbc==5.2.0`, unixODBC and `msodbcsql18` on Debian 12.

Local tests do not establish live SQL schema compatibility, SELECT-only grants,
identity authentication, collation parity, ODBC/container build success,
gateway authentication, EventBus/Teams delivery, deployment, or bank connectivity.