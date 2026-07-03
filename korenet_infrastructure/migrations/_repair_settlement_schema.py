"""
Repair migration: create settlement schema, payment_status_view, and
settlement_transactions table if missing. Ensures korechain-api can
start without 'column settlement_status does not exist' errors.
"""
import json
import os
import sys

import psycopg2

# Connection string sourced from environment (Key Vault -> Workload Identity).
# Never hardcode credentials. Point this at the korenet_fabric database.
_conn_str = (
    os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    or os.environ.get("KORENET_FABRIC_DATABASE_URL", "").strip()
    or os.environ.get("DATABASE_URL", "").strip()
)
if not _conn_str:
    print(
        "KORENET_PG_CONNECTION_STRING (or KORENET_FABRIC_DATABASE_URL / DATABASE_URL) "
        "must be set. Refusing to run without a configured connection string.",
        file=sys.stderr,
    )
    sys.exit(1)

conn = psycopg2.connect(_conn_str)
cur = conn.cursor()
applied = []

# 1. Create settlement schema
cur.execute("SELECT schema_name FROM information_schema.schemata WHERE schema_name = 'settlement'")
if not cur.fetchone():
    cur.execute("CREATE SCHEMA settlement")
    applied.append("CREATE SCHEMA settlement")

# 2. Create base settlement_payments table if missing
cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='settlement' AND tablename='settlement_payments'")
if not cur.fetchone():
    cur.execute("""
        CREATE TABLE settlement.settlement_payments (
            id                  BIGSERIAL PRIMARY KEY,
            payment_id          UUID,
            kore_id             TEXT,
            settlement_status   TEXT NOT NULL DEFAULT 'PENDING',
            current_state       TEXT NOT NULL DEFAULT 'CREATED',
            settlement_type     TEXT,
            amount              NUMERIC(28,8),
            currency            TEXT,
            corridor            TEXT,
            bank_code           TEXT,
            uetr                TEXT,
            posted_at           TIMESTAMPTZ,
            settled_at          TIMESTAMPTZ,
            reconciled_at       TIMESTAMPTZ,
            refreshed_at        TIMESTAMPTZ DEFAULT NOW(),
            created_at          TIMESTAMPTZ DEFAULT NOW(),
            updated_at          TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    applied.append("CREATE TABLE settlement.settlement_payments")

# 3. Create payment_status_view
cur.execute("SELECT viewname FROM pg_views WHERE schemaname='settlement' AND viewname='payment_status_view'")
if not cur.fetchone():
    cur.execute("""
        CREATE OR REPLACE VIEW settlement.payment_status_view AS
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
        FROM settlement.settlement_payments
    """)
    applied.append("CREATE VIEW settlement.payment_status_view")
else:
    # View exists but might be missing settlement_status - replace it
    cur.execute("""
        CREATE OR REPLACE VIEW settlement.payment_status_view AS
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
        FROM settlement.settlement_payments
    """)
    applied.append("REPLACED VIEW settlement.payment_status_view")

# 4. Create settlement_transactions table (queried by GetSettlementStatusAsync)
cur.execute("SELECT tablename FROM pg_tables WHERE schemaname IN ('public','settlement') AND tablename='settlement_transactions'")
if not cur.fetchone():
    cur.execute("""
        CREATE TABLE settlement_transactions (
            id                      BIGSERIAL PRIMARY KEY,
            payment_id              TEXT,
            settlement_reference    TEXT,
            status                  TEXT NOT NULL DEFAULT 'PENDING',
            amount                  NUMERIC(28,8),
            currency                TEXT,
            corridor                TEXT,
            uetr                    TEXT,
            posted_at               TIMESTAMPTZ,
            settled_at              TIMESTAMPTZ,
            reconciled_at           TIMESTAMPTZ,
            created_at              TIMESTAMPTZ DEFAULT NOW(),
            updated_at              TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    applied.append("CREATE TABLE settlement_transactions")

# 5. Ensure ledger_finality schema + transactions table exist
cur.execute("SELECT schema_name FROM information_schema.schemata WHERE schema_name = 'ledger_finality'")
if not cur.fetchone():
    cur.execute("CREATE SCHEMA ledger_finality")
    applied.append("CREATE SCHEMA ledger_finality")

cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='ledger_finality' AND tablename='transactions'")
if not cur.fetchone():
    cur.execute("""
        CREATE TABLE ledger_finality.transactions (
            "Id"            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            "KoreId"        TEXT,
            "CurrentState"  TEXT NOT NULL DEFAULT 'CREATED',
            "Amount"        NUMERIC(28,8),
            "Currency"      TEXT,
            "CreatedAt"     TIMESTAMPTZ DEFAULT NOW(),
            "UpdatedAt"     TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    applied.append("CREATE TABLE ledger_finality.transactions")

conn.commit()
conn.close()
print(json.dumps({"status": "OK", "applied": applied}))
