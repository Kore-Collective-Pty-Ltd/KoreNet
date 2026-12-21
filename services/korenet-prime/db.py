"""SQL Server connection + schema for KoreNet Prime.

Durable backend for the agent registry and the `agent`/`org` memory scopes. The
backend activates only when ``KORENET_SQL_CONNECTION_STRING`` (or
``SQL_CONNECTION_STRING``) is present (sourced from Key Vault via Workload
Identity in-cluster — never inlined). When it is absent, ``get_pool()`` returns
``None`` and callers fall back to the in-memory backend, keeping the service
runnable in local/dev.
"""

from __future__ import annotations

import os
import threading
from contextlib import contextmanager
from typing import Any, Optional

_SQL_CONN = (
    os.getenv("KORENET_SQL_CONNECTION_STRING", "").strip()
    or os.getenv("SQL_CONNECTION_STRING", "").strip()
)

_CONNECT_TIMEOUT = int(os.getenv("KORENET_SQL_CONNECT_TIMEOUT", "30"))

_lock = threading.Lock()
_pool: Optional[Any] = None
_schema_ready = False

_SCHEMA_STATEMENTS = (
    """
IF OBJECT_ID('dbo.korenet_prime_agents', 'U') IS NULL
CREATE TABLE dbo.korenet_prime_agents (
    agent_id      NVARCHAR(128) NOT NULL PRIMARY KEY,
    display_name  NVARCHAR(256) NOT NULL,
    capabilities  NVARCHAR(MAX) NOT NULL DEFAULT '[]',
    tier          INT NOT NULL DEFAULT 0,
    registered_at DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at    DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME()
)
""",
    """
IF OBJECT_ID('dbo.korenet_prime_memory', 'U') IS NULL
CREATE TABLE dbo.korenet_prime_memory (
    scope      NVARCHAR(64) NOT NULL,
    mem_key    NVARCHAR(256) NOT NULL,
    value      NVARCHAR(MAX) NOT NULL,
    meta       NVARCHAR(MAX) NOT NULL DEFAULT '{}',
    embedding  NVARCHAR(MAX) NULL,
    expires_at DATETIME2(7) NULL,
    updated_at DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_korenet_prime_memory PRIMARY KEY (scope, mem_key)
)
""",
    """
IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = 'ix_korenet_prime_memory_scope'
      AND object_id = OBJECT_ID('dbo.korenet_prime_memory')
)
CREATE INDEX ix_korenet_prime_memory_scope
    ON dbo.korenet_prime_memory (scope)
""",
    """
IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = 'ix_korenet_prime_memory_expires'
      AND object_id = OBJECT_ID('dbo.korenet_prime_memory')
)
CREATE INDEX ix_korenet_prime_memory_expires
    ON dbo.korenet_prime_memory (expires_at)
""",
)


class SqlConnectionError(RuntimeError):
    """Redacted SQL driver failure: expose only a validated SQLSTATE."""

    def __init__(self, error: Exception) -> None:
        arguments = getattr(error, "args", ())
        candidate = arguments[0] if len(arguments) >= 2 else None
        self.sqlstate = (
            candidate
            if isinstance(candidate, str)
            and len(candidate) == 5
            and candidate.isalnum()
            and candidate.isascii()
            else "UNAVAILABLE"
        )
        super().__init__(f"SQL connection unavailable (SQLSTATE={self.sqlstate})")


class _Pool:
    """Minimal connection-pool surface (``pool.connection()``) over pyodbc.

    ODBC connection pooling is handled by the driver manager; each acquire
    returns a fresh autocommit connection.
    """

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    @contextmanager
    def connection(self):
        import pyodbc

        try:
            conn = pyodbc.connect(self._dsn, autocommit=True, timeout=_CONNECT_TIMEOUT)
        except pyodbc.Error as error:
            raise SqlConnectionError(error) from None
        try:
            expected = os.getenv("KORENET_SQL_EXPECTED_DATABASE", "").strip()
            if (
                not expected
                and os.getenv("KORENET_MEMORY_REQUIRE_DURABLE", "false").strip().lower()
                == "true"
            ):
                raise RuntimeError("An approved SQL database target is required")
            if expected and conn.execute("SELECT DB_NAME()").fetchone()[0] != expected:
                raise RuntimeError(
                    "Configured SQL database does not match the approved target"
                )
            yield conn
        finally:
            conn.close()


def is_configured() -> bool:
    return bool(_SQL_CONN)


def check_connection() -> bool:
    """Verify the approved SQL database without schema initialization or writes."""
    expected = os.getenv("KORENET_SQL_EXPECTED_DATABASE", "").strip()
    if not _SQL_CONN or not expected:
        return False
    import pyodbc

    conn = pyodbc.connect(_SQL_CONN, autocommit=True, timeout=_CONNECT_TIMEOUT)
    try:
        return conn.execute("SELECT DB_NAME()").fetchone()[0] == expected
    finally:
        conn.close()


def get_pool() -> Optional[Any]:
    """Return the lazily-initialised connection pool, or ``None`` if SQL Server
    is not configured. Ensures the schema exists on first use. ``pyodbc`` is
    imported lazily so the service runs without it when SQL Server is unused."""
    global _pool, _schema_ready
    if not _SQL_CONN:
        return None
    if _pool is None:
        with _lock:
            if _pool is None:
                _pool = _Pool(_SQL_CONN)
    if not _schema_ready:
        with _lock:
            if not _schema_ready:
                with _pool.connection() as conn:
                    for statement in _SCHEMA_STATEMENTS:
                        conn.execute(statement)
                _schema_ready = True
    return _pool


def readiness() -> bool:
    """Probe an initialized backend without creating schema from a health request."""
    if _pool is None or not _schema_ready:
        return False
    with _pool.connection() as conn:
        return conn.execute("SELECT 1").fetchone()[0] == 1
