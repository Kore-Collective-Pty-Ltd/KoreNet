"""Postgres connection pool + schema for KoreNet Prime.

Durable backend for the agent registry and the `agent`/`org` memory scopes. The
pool activates only when ``KORENET_PG_CONNECTION_STRING`` is present (sourced
from Key Vault via Workload Identity in-cluster — never inlined). When it is
absent, ``get_pool()`` returns ``None`` and callers fall back to the in-memory
backend, keeping the service runnable in local/dev.
"""

from __future__ import annotations

import os
import threading
from typing import Any, Optional

_PG_CONN = os.getenv("KORENET_PG_CONNECTION_STRING", "").strip()

_lock = threading.Lock()
_pool: Optional[Any] = None
_schema_ready = False

_SCHEMA = """
CREATE TABLE IF NOT EXISTS korenet_prime_agents (
    agent_id      TEXT PRIMARY KEY,
    display_name  TEXT NOT NULL,
    capabilities  JSONB NOT NULL DEFAULT '[]'::jsonb,
    tier          INTEGER NOT NULL DEFAULT 0,
    registered_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS korenet_prime_memory (
    scope      TEXT NOT NULL,
    mem_key    TEXT NOT NULL,
    value      JSONB NOT NULL,
    meta       JSONB NOT NULL DEFAULT '{}'::jsonb,
    embedding  JSONB,
    expires_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (scope, mem_key)
);

CREATE INDEX IF NOT EXISTS ix_korenet_prime_memory_scope
    ON korenet_prime_memory (scope);
CREATE INDEX IF NOT EXISTS ix_korenet_prime_memory_expires
    ON korenet_prime_memory (expires_at);
"""


def is_configured() -> bool:
    return bool(_PG_CONN)


def get_pool() -> Optional[Any]:
    """Return the lazily-initialised connection pool, or ``None`` if Postgres
    is not configured. Ensures the schema exists on first use. ``psycopg_pool``
    is imported lazily so the service runs without it when Postgres is unused."""
    global _pool, _schema_ready
    if not _PG_CONN:
        return None
    if _pool is None:
        with _lock:
            if _pool is None:
                from psycopg_pool import ConnectionPool

                _pool = ConnectionPool(
                    conninfo=_PG_CONN,
                    min_size=1,
                    max_size=int(os.getenv("KORENET_PG_MAX_POOL", "8")),
                    open=True,
                    kwargs={"autocommit": True},
                )
    if not _schema_ready:
        with _lock:
            if not _schema_ready:
                with _pool.connection() as conn:
                    conn.execute(_SCHEMA)
                _schema_ready = True
    return _pool
