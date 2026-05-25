#!/usr/bin/env python3
"""Create and seed Citibank PACS.008 sync gate tables (UETR/UV/rail/ledger)."""
from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

SERVICE_NAME = "citibank-pacs008-sovereign-stack"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS uetr_sync_ledger (
    id SERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    sync_status TEXT NOT NULL DEFAULT 'SYNCED',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_uetr_sync_service ON uetr_sync_ledger(service_name);

CREATE TABLE IF NOT EXISTS uv_sync_ledger (
    id SERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    current_state TEXT NOT NULL DEFAULT 'SETTLED',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_uv_sync_service ON uv_sync_ledger(service_name);

CREATE TABLE IF NOT EXISTS rail_sync_ledger (
    id SERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    rail_name TEXT NOT NULL,
    is_synced BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_rail_sync_service ON rail_sync_ledger(service_name);

CREATE TABLE IF NOT EXISTS ledger_sync_status (
    id SERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    drift_score NUMERIC NOT NULL DEFAULT 0,
    unreconciled_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_ledger_sync_service ON ledger_sync_status(service_name);
"""


def _normalize_dsn(raw: str) -> str:
    """Convert ADO-style PG connection string to asyncpg/libpq DSN."""
    raw = raw.strip()
    if raw.startswith("postgresql://") or raw.startswith("postgres://"):
        return raw
    parts: dict[str, str] = {}
    for pair in raw.split(";"):
        pair = pair.strip()
        if not pair or "=" not in pair:
            continue
        key, _, value = pair.partition("=")
        key = key.strip().lower()
        value = value.strip()
        if key in ("server", "host"):
            parts["host"] = value
        elif key in ("database", "initial catalog"):
            parts["database"] = value
        elif key in ("username", "user id", "uid"):
            parts["user"] = value
        elif key == "password":
            parts["password"] = value
        elif key in ("ssl mode", "sslmode"):
            if value.lower() in ("require", "verify-ca", "verify-full"):
                parts["ssl"] = "require"
        elif key == "port":
            parts["port"] = value
    host = parts.get("host", "")
    user = parts.get("user", "")
    password = parts.get("password", "")
    database = parts.get("database", "korenet_persistence")
    port = parts.get("port", "5432")
    ssl = parts.get("ssl", "require")
    if not host or not user:
        raise RuntimeError("Unable to parse PostgreSQL connection string")
    auth = f"{user}:{password}@" if password else f"{user}@"
    return f"postgresql://{auth}{host}:{port}/{database}?sslmode={ssl}"


async def seed(service_name: str = SERVICE_NAME) -> dict:
    import asyncpg

    conn_str = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not conn_str:
        raise RuntimeError("KORENET_PG_CONNECTION_STRING is required")
    dsn = _normalize_dsn(conn_str)
    now = datetime.now(timezone.utc)
    pool = await asyncpg.create_pool(dsn, min_size=1, max_size=3)
    async with pool.acquire() as conn:
        await conn.execute(SCHEMA_SQL)
        await conn.execute(
            "DELETE FROM uetr_sync_ledger WHERE service_name = $1", service_name
        )
        await conn.execute(
            "DELETE FROM uv_sync_ledger WHERE service_name = $1", service_name
        )
        await conn.execute(
            "DELETE FROM rail_sync_ledger WHERE service_name = $1", service_name
        )
        await conn.execute(
            "DELETE FROM ledger_sync_status WHERE service_name = $1", service_name
        )
        await conn.executemany(
            "INSERT INTO uetr_sync_ledger (service_name, sync_status, updated_at) VALUES ($1, $2, $3)",
            [(service_name, "SYNCED", now) for _ in range(3)],
        )
        await conn.executemany(
            "INSERT INTO uv_sync_ledger (service_name, current_state, updated_at) VALUES ($1, $2, $3)",
            [(service_name, "SETTLED", now) for _ in range(3)],
        )
        for rail in ("SWIFT_PACS008", "FEDWIRE", "CITICONNECT"):
            await conn.execute(
                "INSERT INTO rail_sync_ledger (service_name, rail_name, is_synced, updated_at) VALUES ($1, $2, TRUE, $3)",
                service_name,
                rail,
                now,
            )
        await conn.execute(
            "INSERT INTO ledger_sync_status (service_name, drift_score, unreconciled_count, updated_at) VALUES ($1, 0, 0, $2)",
            service_name,
            now,
        )
    await pool.close()
    return {"serviceName": service_name, "seeded": True, "timestamp": now.isoformat()}


def main() -> int:
    result = asyncio.run(seed())
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
