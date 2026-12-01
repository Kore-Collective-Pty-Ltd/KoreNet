"""
Repair migration (Azure SQL / pyodbc port): create settlement schema,
payment_status_view, and settlement_transactions table if missing. Ensures
korechain-api can start without 'Invalid column name settlement_status'
errors. Originally written for PostgreSQL; converted during the repo-wide
PostgreSQL -> Azure SQL retirement.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    pyodbc_connect,
    resolve_sql_connection_string,
)

# Connection string sourced from environment (Key Vault -> Workload Identity).
# Never hardcode credentials.
_conn_str = (
    resolve_sql_connection_string()
    or os.environ.get("KORENET_FABRIC_SQL_CONNECTION_STRING", "").strip()
    or os.environ.get("SQL_CONNECTION_STRING", "").strip()
)
if not _conn_str:
    print(
        "KORENET_SQL_CONNECTION_STRING (or SQL_CONNECTION_STRING / "
        "ConnectionStrings__SqlConnection / SQL_SERVER+SQL_DATABASE) must be "
        "set. Refusing to run without a configured connection string.",
        file=sys.stderr,
    )
    sys.exit(1)

conn = pyodbc_connect(_conn_str)
cur = conn.cursor()
applied = []

# 1. Create settlement schema
cur.execute(
    "SELECT name FROM sys.schemas WHERE name = 'settlement'"
)
if not cur.fetchone():
    cur.execute("CREATE SCHEMA settlement")
    applied.append("CREATE SCHEMA settlement")

# 2. Create base settlement_payments table if missing
cur.execute(
    "SELECT 1 FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id "
    "WHERE s.name='settlement' AND t.name='settlement_payments'"
)
if not cur.fetchone():
    cur.execute("""
        CREATE TABLE settlement.settlement_payments (
            id                  BIGINT IDENTITY(1,1) PRIMARY KEY,
            payment_id          UNIQUEIDENTIFIER,
            kore_id             NVARCHAR(256),
            settlement_status   NVARCHAR(64) NOT NULL DEFAULT 'PENDING',
            current_state       NVARCHAR(64) NOT NULL DEFAULT 'CREATED',
            settlement_type     NVARCHAR(64),
            amount              NUMERIC(28,8),
            currency            NVARCHAR(16),
            corridor            NVARCHAR(128),
            bank_code           NVARCHAR(64),
            uetr                NVARCHAR(256),
            posted_at           DATETIME2,
            settled_at          DATETIME2,
            reconciled_at       DATETIME2,
            refreshed_at        DATETIME2 DEFAULT SYSUTCDATETIME(),
            created_at          DATETIME2 DEFAULT SYSUTCDATETIME(),
            updated_at          DATETIME2 DEFAULT SYSUTCDATETIME()
        )
    """)
    applied.append("CREATE TABLE settlement.settlement_payments")

# 3. Create payment_status_view (CREATE OR ALTER VIEW must be the only
# statement in its batch, so it runs through EXEC()).
cur.execute(
    "SELECT 1 FROM sys.views v JOIN sys.schemas s ON s.schema_id = v.schema_id "
    "WHERE s.name='settlement' AND v.name='payment_status_view'"
)
view_exists = cur.fetchone() is not None
cur.execute(
    """
    EXEC(N'CREATE OR ALTER VIEW settlement.payment_status_view AS
        SELECT
            id,
            payment_id,
            kore_id,
            settlement_status,
            current_state,
            settlement_type,
            amount,
            currency,
            corridor,
            bank_code,
            uetr,
            posted_at,
            settled_at,
            reconciled_at,
            refreshed_at,
            created_at,
            updated_at
        FROM settlement.settlement_payments')
    """
)
applied.append(
    "REPLACED VIEW settlement.payment_status_view"
    if view_exists
    else "CREATE VIEW settlement.payment_status_view"
)

# 4. Create settlement_transactions table (queried by GetSettlementStatusAsync)
cur.execute(
    "SELECT 1 FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id "
    "WHERE s.name IN ('dbo','settlement') AND t.name='settlement_transactions'"
)
if not cur.fetchone():
    cur.execute("""
        CREATE TABLE settlement_transactions (
            id                      BIGINT IDENTITY(1,1) PRIMARY KEY,
            payment_id              NVARCHAR(256),
            settlement_reference    NVARCHAR(256),
            status                  NVARCHAR(64) NOT NULL DEFAULT 'PENDING',
            amount                  NUMERIC(28,8),
            currency                NVARCHAR(16),
            corridor                NVARCHAR(128),
            uetr                    NVARCHAR(256),
            posted_at               DATETIME2,
            settled_at              DATETIME2,
            reconciled_at           DATETIME2,
            created_at              DATETIME2 DEFAULT SYSUTCDATETIME(),
            updated_at              DATETIME2 DEFAULT SYSUTCDATETIME()
        )
    """)
    applied.append("CREATE TABLE settlement_transactions")

# 5. Ensure ledger_finality schema + transactions table exist
cur.execute(
    "SELECT name FROM sys.schemas WHERE name = 'ledger_finality'"
)
if not cur.fetchone():
    cur.execute("CREATE SCHEMA ledger_finality")
    applied.append("CREATE SCHEMA ledger_finality")

cur.execute(
    "SELECT 1 FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id "
    "WHERE s.name='ledger_finality' AND t.name='transactions'"
)
if not cur.fetchone():
    cur.execute("""
        CREATE TABLE ledger_finality.transactions (
            [Id]            UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
            [KoreId]        NVARCHAR(256),
            [CurrentState]  NVARCHAR(64) NOT NULL DEFAULT 'CREATED',
            [Amount]        NUMERIC(28,8),
            [Currency]      NVARCHAR(16),
            [CreatedAt]     DATETIME2 DEFAULT SYSUTCDATETIME(),
            [UpdatedAt]     DATETIME2 DEFAULT SYSUTCDATETIME()
        )
    """)
    applied.append("CREATE TABLE ledger_finality.transactions")

conn.commit()
conn.close()
print(json.dumps({"status": "OK", "applied": applied}))
