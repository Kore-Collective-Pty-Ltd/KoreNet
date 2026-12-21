# Bank Dashboard SQL Server Source

The compatibility module `wealth_pg.py` now uses pyodbc and Microsoft ODBC
Driver 18, installed by this service's Dockerfile. There is no PostgreSQL
configuration fallback. No schema or data migration is executed by this service.

## Configuration

- `BANK_DASHBOARD_SQL_CONNECTION_STRING`: preferred service-scoped ODBC DSN.
- `KORENET_SQL_CONNECTION_STRING`: fallback ODBC DSN from the existing environment.
- Deployment reference: `bank-dashboard-sql` Secret, key `SQL_CONNECTION_STRING`.
  Provision it through the approved secret-management path; no secret is included here.
- Supply an explicit target database, Driver 18, `Encrypt=yes`,
  `TrustServerCertificate=no`, and an authorized read-only SQL Server identity.
- `available()` reports driver/configuration presence, not database readiness.

Each query uses a new non-autocommit connection, a 10-second login/query/lock
timeout, REPEATABLE READ isolation, rollback and close. ODBC access-mode READ_ONLY
is a driver hint, not a security boundary. Before reading data, the adapter checks
effective database and referenced-object permissions with `sys.fn_my_permissions`.
Non-read permissions or missing SELECT permission fail closed. Use a dedicated
SELECT-only principal, not a shared writer, db_owner or sysadmin identity.

## Table Mapping

Existing qualified names and columns are unchanged on SQL Server:

| Reader | SQL Server source |
| --- | --- |
| accounts, treasury positions | `ledger.ledger_accounts` |
| recent entries | `ledger.ledger_entries` |
| cards | `card_issuance.issued_cards` |
| crypto summary | `treasury_crypto.treasury_crypto_payment_intents`, `treasury_crypto.treasury_crypto_liquidity_credits`, `treasury_crypto.treasury_crypto_market_orders` |
| payments, payment summary | `payments_sa.transactions` |
| settlement gaps | `payments_sa.transactions`, `payments_sa.clearing_confirmations` |

These tables belong to upstream ledger/card/treasury/payment services. Their owners
must provision and migrate authoritative records before cutover. Preserve integer
cents as BIGINT and monetary NUMERIC precision/scale as DECIMAL, not FLOAT/REAL.
Preserve source timestamp offsets with DATETIMEOFFSET where applicable, identifiers,
nullability, and foreign-key relationships. Do not generate replacement records.
No service-owned DDL was found, so this lane adds no migration script.

Queries use TOP, ODBC question-mark parameters, and BIT historical flags.
Amounts remain exact strings; null amounts remain null. Fractional cents and
floating-point monetary values are rejected. Configured-source failures return an
explicit error instead of falling back to another source. Existing observability
routes sanitized errors; upstream API fallback remains for unconfigured sources.

## Local Validation

Run the isolated adapter tests without database access:

```powershell
python -m pytest -c NUL --rootdir=services/bank-dashboard --confcutdir=services/bank-dashboard/tests -p no:cacheprovider services/bank-dashboard/tests/test_wealth_sql.py services/bank-dashboard/tests/test_bank_dashboard_smoke.py -q
```

Tests use driver and observability doubles. Live schema/permission validation,
source-to-target reconciliation, secret provisioning and an image build remain
external cutover prerequisites, not evidence supplied by these tests.