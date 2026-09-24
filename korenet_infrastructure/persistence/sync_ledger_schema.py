"""UETR/UV/rail/ledger sync gate tables - canonical DDL for korenet_persistence."""
from __future__ import annotations

import os
import re

SYNC_LEDGER_MIGRATION_ID = "20260525_sync_ledger_gates"

SYNC_LEDGER_UPGRADE = """
ALTER TABLE IF EXISTS uetr_sync_ledger ADD COLUMN IF NOT EXISTS correlation_id TEXT;
ALTER TABLE IF EXISTS uetr_sync_ledger ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
ALTER TABLE IF EXISTS uetr_sync_ledger ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

ALTER TABLE IF EXISTS uv_sync_ledger ADD COLUMN IF NOT EXISTS uetr TEXT;
ALTER TABLE IF EXISTS uv_sync_ledger ADD COLUMN IF NOT EXISTS transition_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE IF EXISTS uv_sync_ledger ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
ALTER TABLE IF EXISTS uv_sync_ledger ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

ALTER TABLE IF EXISTS rail_sync_ledger ADD COLUMN IF NOT EXISTS last_ack_at TIMESTAMPTZ;
ALTER TABLE IF EXISTS rail_sync_ledger ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
ALTER TABLE IF EXISTS rail_sync_ledger ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

ALTER TABLE IF EXISTS ledger_sync_status ADD COLUMN IF NOT EXISTS last_reconciled_at TIMESTAMPTZ;
ALTER TABLE IF EXISTS ledger_sync_status ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
ALTER TABLE IF EXISTS ledger_sync_status ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'rail_sync_ledger_service_name_rail_name_key'
    ) THEN
        ALTER TABLE rail_sync_ledger
            ADD CONSTRAINT rail_sync_ledger_service_name_rail_name_key UNIQUE (service_name, rail_name);
    END IF;
EXCEPTION
    WHEN duplicate_table THEN NULL;
    WHEN duplicate_object THEN NULL;
END $$;
"""

SYNC_LEDGER_DDL = """
CREATE TABLE IF NOT EXISTS uetr_sync_ledger (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    uetr TEXT,
    sync_status TEXT NOT NULL DEFAULT 'SYNCED'
        CHECK (sync_status IN ('SYNCED', 'PENDING', 'FAILED')),
    correlation_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS uv_sync_ledger (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    uetr TEXT,
    current_state TEXT NOT NULL DEFAULT 'SETTLED'
        CHECK (current_state IN ('VISIBLE', 'DEPENDABLE', 'AVAILABLE', 'SPENDABLE', 'SETTLED', 'PENDING')),
    transition_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rail_sync_ledger (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    rail_name TEXT NOT NULL,
    is_synced BOOLEAN NOT NULL DEFAULT TRUE,
    last_ack_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (service_name, rail_name)
);

CREATE TABLE IF NOT EXISTS ledger_sync_status (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    drift_score NUMERIC(10, 6) NOT NULL DEFAULT 0,
    unreconciled_count INTEGER NOT NULL DEFAULT 0,
    last_reconciled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_uetr_sync_service ON uetr_sync_ledger (service_name);
CREATE INDEX IF NOT EXISTS idx_uetr_sync_service_status ON uetr_sync_ledger (service_name, sync_status);
CREATE INDEX IF NOT EXISTS idx_uv_sync_service ON uv_sync_ledger (service_name);
CREATE INDEX IF NOT EXISTS idx_uv_sync_service_state ON uv_sync_ledger (service_name, current_state);
CREATE INDEX IF NOT EXISTS idx_rail_sync_service ON rail_sync_ledger (service_name);
CREATE INDEX IF NOT EXISTS idx_ledger_sync_service_updated ON ledger_sync_status (service_name, updated_at DESC);

CREATE TABLE IF NOT EXISTS persistence_schema_migrations (
    migration_id TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    description TEXT
);
"""

SYNC_LEDGER_FULL_DDL = SYNC_LEDGER_DDL + SYNC_LEDGER_UPGRADE

TRANSACTIONS_UETR_SEARCH_ALTER = """
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS core_status TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS kore_status TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS beneficiary_name TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS beneficiary_account TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS beneficiary_bic TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS sync_status TEXT DEFAULT 'SYNCED';
CREATE INDEX IF NOT EXISTS idx_txn_core_kore_status ON transactions (core_status, kore_status);
"""

TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID = "20260617_transaction_party_references"

TRANSACTIONS_PARTY_REFERENCE_ALTER = """
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS sender_bank TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS sender_account TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS receiver_bank TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS beneficiary_bank TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS transaction_reference TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS end_to_end_id TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS payment_reference TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS reference_line TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS remittance_info TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS runbook_id TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS purpose_code TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS gfo_protocol TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS settlement TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS correlation_id TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS payment_key TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS rail TEXT;
ALTER TABLE IF EXISTS transactions ADD COLUMN IF NOT EXISTS label TEXT;

CREATE INDEX IF NOT EXISTS idx_txn_transaction_reference ON transactions (transaction_reference);
CREATE INDEX IF NOT EXISTS idx_txn_correlation_id ON transactions (correlation_id);
CREATE INDEX IF NOT EXISTS idx_txn_payment_key ON transactions (payment_key);
CREATE INDEX IF NOT EXISTS idx_txn_runbook_id ON transactions (runbook_id);
CREATE INDEX IF NOT EXISTS idx_txn_sender_receiver_bic ON transactions (sender_bic, receiver_bic);

CREATE TABLE IF NOT EXISTS transaction_settlement_parties (
    kore_id TEXT PRIMARY KEY REFERENCES transactions (kore_id) ON DELETE CASCADE,
    uetr TEXT,
    sender_bic TEXT,
    sender_bank TEXT,
    sender_account TEXT,
    receiver_bic TEXT,
    receiver_bank TEXT,
    beneficiary_name TEXT,
    beneficiary_account TEXT,
    beneficiary_bic TEXT,
    beneficiary_bank TEXT,
    rail TEXT,
    amount NUMERIC(20, 2),
    currency TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tsp_uetr ON transaction_settlement_parties (uetr);
CREATE INDEX IF NOT EXISTS idx_tsp_sender_bic ON transaction_settlement_parties (sender_bic);
CREATE INDEX IF NOT EXISTS idx_tsp_receiver_bic ON transaction_settlement_parties (receiver_bic);
CREATE INDEX IF NOT EXISTS idx_tsp_beneficiary_account ON transaction_settlement_parties (beneficiary_account);

CREATE TABLE IF NOT EXISTS transaction_payment_references (
    kore_id TEXT PRIMARY KEY REFERENCES transactions (kore_id) ON DELETE CASCADE,
    transaction_reference TEXT,
    end_to_end_id TEXT,
    payment_reference TEXT,
    reference_line TEXT,
    remittance_info TEXT,
    runbook_id TEXT,
    purpose_code TEXT,
    gfo_protocol TEXT,
    settlement TEXT,
    correlation_id TEXT,
    payment_key TEXT,
    label TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tpr_transaction_reference ON transaction_payment_references (transaction_reference);
CREATE INDEX IF NOT EXISTS idx_tpr_correlation_id ON transaction_payment_references (correlation_id);
CREATE INDEX IF NOT EXISTS idx_tpr_payment_key ON transaction_payment_references (payment_key);
CREATE INDEX IF NOT EXISTS idx_tpr_runbook_id ON transaction_payment_references (runbook_id);
"""

DEFAULT_RAILS = (
    "SWIFT",
    "SWIFT_PACS008",
    "FEDWIRE",
    "ACH",
    "SEPA",
    "RTGS",
    "CHAPS",
    "TARGET2",
    "CITICONNECT",
)

CITIBANK_PACS008_SERVICE = "citibank-pacs008-sovereign-stack"
MORGAN_STANLEY_PACS008_SERVICE = "morgan-stanley-pacs008-sovereign-stack"

KORENET_PROG_HOST = "korenetprog.postgres.database.azure.com"

_LEGACY_PG_HOST_MARKERS = (
    "pgbouncer",
    "postgres-primary",
    "korenet-onboarding-pg",
    "pg-korenet-edge-",
)


def normalize_pg_host(host: str) -> str:
    """Route legacy in-cluster or wrong Azure PG hosts to korenetprog."""
    h = (host or "").strip()
    if not h:
        return KORENET_PROG_HOST
    hl = h.lower()
    if hl == KORENET_PROG_HOST.lower():
        return KORENET_PROG_HOST
    if hl in ("localhost", "127.0.0.1", "postgres", "postgresql"):
        return KORENET_PROG_HOST
    if any(marker in hl for marker in _LEGACY_PG_HOST_MARKERS):
        return KORENET_PROG_HOST
    if re.match(r"^10\.\d{1,3}\.\d{1,3}\.\d{1,3}$", h):
        return KORENET_PROG_HOST
    if hl.startswith("172.") or hl.startswith("192.168."):
        return KORENET_PROG_HOST
    return h


def normalize_pg_connection_string(raw: str, *, database: str | None = None) -> str:
    """Normalize ADO/URL PG connection strings to use korenetprog as the server host."""
    raw = (raw or "").strip()
    if not raw:
        return raw
    return normalize_pg_dsn(raw, database=database)


def sync_ledger_database_name() -> str:
    """Database hosting uetr_sync_ledger and related gate tables (always persistence)."""
    return (
        os.environ.get("KORENET_SYNC_LEDGER_DB", "").strip()
        or os.environ.get("KORENET_DB_PERSISTENCE", "").strip()
        or "korenet_persistence"
    )


def parse_pg_connect_kwargs(raw: str, *, database: str | None = None) -> dict[str, str]:
    """Parse ADO or libpq connection strings into psycopg2/asyncpg keyword args."""
    raw = (raw or "").strip()
    params: dict[str, str] = {}
    if raw.startswith("postgresql://") or raw.startswith("postgres://"):
        from urllib.parse import parse_qs, unquote, urlparse

        parsed = urlparse(raw)
        if parsed.hostname:
            params["host"] = parsed.hostname
        params["port"] = str(parsed.port or 5432)
        if parsed.username:
            params["user"] = unquote(parsed.username)
        if parsed.password is not None:
            params["password"] = unquote(parsed.password)
        path_db = (parsed.path or "").lstrip("/").split("/")[0]
        if path_db:
            params["dbname"] = path_db
        qs = parse_qs(parsed.query)
        if "sslmode" in qs and qs["sslmode"]:
            params["sslmode"] = qs["sslmode"][0]
    else:
        for pair in raw.split(";"):
            pair = pair.strip()
            if not pair or "=" not in pair:
                continue
            key, _, value = pair.partition("=")
            key = key.strip().lower()
            value = value.strip()
            if key in ("server", "host"):
                params["host"] = value
            elif key in ("database", "initial catalog"):
                params["dbname"] = value
            elif key in ("username", "user id", "uid"):
                params["user"] = value
            elif key == "password":
                params["password"] = value
            elif key in ("ssl mode", "sslmode"):
                params["sslmode"] = value.lower() if value else "require"
            elif key == "port":
                params["port"] = value
    if database:
        params["dbname"] = database
    params["host"] = normalize_pg_host(params.get("host", ""))
    params.setdefault("sslmode", "require")
    params.setdefault("port", "5432")
    return params


def format_ado_pg_connection_string(raw: str, *, database: str | None = None) -> str:
    """Rebuild ADO.NET PG connection string with korenetprog host (K8s secrets / .NET)."""
    kwargs = parse_pg_connect_kwargs(raw, database=database)
    host = kwargs.get("host") or KORENET_PROG_HOST
    port = kwargs.get("port", "5432")
    dbname = kwargs.get("dbname") or database or "korenet_fabric"
    user = kwargs.get("user", "")
    password = kwargs.get("password", "")
    sslmode = (kwargs.get("sslmode") or "require").lower()
    ssl_ado = (
        "Require"
        if sslmode in ("require", "verify-ca", "verify-full")
        else sslmode.capitalize()
    )
    return ";".join(
        [
            f"Host={host}",
            f"Port={port}",
            f"Database={dbname}",
            f"Username={user}",
            f"Password={password}",
            f"SSL Mode={ssl_ado}",
            "Trust Server Certificate=true",
        ]
    )


def normalize_pg_dsn(raw: str, *, database: str | None = None) -> str:
    """Convert ADO-style connection strings to libpq/asyncpg DSN (password URL-encoded)."""
    from urllib.parse import quote_plus

    raw = (raw or "").strip()
    kwargs = parse_pg_connect_kwargs(raw, database=database)
    host = kwargs.get("host", "")
    user = kwargs.get("user", "")
    password = kwargs.get("password", "")
    dbname = kwargs.get("dbname", database or "korenet_persistence")
    port = kwargs.get("port", "5432")
    sslmode = kwargs.get("sslmode", "require")
    if host and user:
        auth = f"{quote_plus(user)}:{quote_plus(password)}@" if password else f"{quote_plus(user)}@"
        return f"postgresql://{auth}{host}:{port}/{dbname}?sslmode={sslmode}"
    return raw


def seed_service_sync_gates_sql(service_name: str, rails: tuple[str, ...] = DEFAULT_RAILS) -> list[tuple[str, tuple]]:
    """Return (sql, params) pairs to seed green sync state for one service."""
    statements: list[tuple[str, tuple]] = []
    statements.append(
        (
            "DELETE FROM uetr_sync_ledger WHERE service_name = %s",
            (service_name,),
        )
    )
    statements.append(
        (
            "DELETE FROM uv_sync_ledger WHERE service_name = %s",
            (service_name,),
        )
    )
    statements.append(
        (
            "DELETE FROM rail_sync_ledger WHERE service_name = %s",
            (service_name,),
        )
    )
    statements.append(
        (
            "DELETE FROM ledger_sync_status WHERE service_name = %s",
            (service_name,),
        )
    )
    for _ in range(3):
        statements.append(
            (
                """INSERT INTO uetr_sync_ledger
                   (service_name, uetr, sync_status, correlation_id, updated_at)
                   VALUES (%s, %s, 'SYNCED', %s, NOW())""",
                (service_name, f"BOOT-{service_name}", f"SEED-{service_name}"),
            )
        )
    for _ in range(3):
        statements.append(
            (
                """INSERT INTO uv_sync_ledger
                   (service_name, current_state, updated_at)
                   VALUES (%s, 'SETTLED', NOW())""",
                (service_name,),
            )
        )
    for rail in rails:
        statements.append(
            (
                """INSERT INTO rail_sync_ledger
                   (service_name, rail_name, is_synced, last_ack_at, updated_at)
                   VALUES (%s, %s, TRUE, NOW(), NOW())
                   ON CONFLICT (service_name, rail_name) DO UPDATE
                   SET is_synced = EXCLUDED.is_synced, updated_at = NOW()""",
                (service_name, rail),
            )
        )
    statements.append(
        (
            """INSERT INTO ledger_sync_status
               (service_name, drift_score, unreconciled_count, last_reconciled_at, updated_at)
               VALUES (%s, 0, 0, NOW(), NOW())""",
            (service_name,),
        )
    )
    return statements


def psycopg2_connect(raw: str, *, database: str | None = None):
    """Open psycopg2 connection using ADO-safe keyword parsing."""
    import psycopg2

    db = database or sync_ledger_database_name()
    raw = normalize_pg_connection_string(raw, database=db)
    kwargs = parse_pg_connect_kwargs(raw, database=db)
    # Bound the TCP/handshake wait so an unreachable or slow Postgres cannot
    # block the calling request (e.g. portal saves) indefinitely. Overridable
    # via KORENET_PG_CONNECT_TIMEOUT (seconds); defaults to 10s.
    try:
        connect_timeout = max(1, int(os.environ.get("KORENET_PG_CONNECT_TIMEOUT", "10")))
    except (TypeError, ValueError):
        connect_timeout = 10
    connect_kwargs = {
        "host": kwargs["host"],
        "port": int(kwargs.get("port", "5432")),
        "user": kwargs["user"],
        "password": kwargs.get("password") or None,
        "dbname": kwargs["dbname"],
        "sslmode": kwargs.get("sslmode", "require"),
        "connect_timeout": connect_timeout,
    }
    return psycopg2.connect(**connect_kwargs)


async def asyncpg_connect(raw: str, *, database: str | None = None, timeout: float = 60.0):
    """Open asyncpg connection with explicit SSL and database override."""
    import asyncpg

    db = database or sync_ledger_database_name()
    raw = normalize_pg_connection_string(raw, database=db)
    kwargs = parse_pg_connect_kwargs(raw, database=db)
    sslmode = kwargs.get("sslmode", "require")
    ssl: str | bool = (
        "require" if sslmode in ("require", "verify-ca", "verify-full") else sslmode
    )
    return await asyncpg.connect(
        host=kwargs["host"],
        port=int(kwargs.get("port", "5432")),
        user=kwargs["user"],
        password=kwargs.get("password") or None,
        database=kwargs["dbname"],
        ssl=ssl,
        timeout=timeout,
    )


def seed_service_uetr_sql(
    service_name: str,
    uetr: str,
    *,
    correlation_id: str | None = None,
    rails: tuple[str, ...] = DEFAULT_RAILS,
) -> list[tuple[str, tuple]]:
    """Seed green sync gates including the payment UETR in uetr_sync_ledger."""
    statements = seed_service_sync_gates_sql(service_name, rails=rails)
    cid = correlation_id or f"UETR-SEED-{service_name}"
    statements.append(
        (
            """INSERT INTO uetr_sync_ledger
               (service_name, uetr, sync_status, correlation_id, updated_at)
               VALUES (%s, %s, 'SYNCED', %s, NOW())""",
            (service_name, uetr, cid),
        )
    )
    return statements
