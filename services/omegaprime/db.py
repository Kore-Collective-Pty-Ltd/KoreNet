"""OmegaPrime persistence wiring — MSSQL primary, in-memory dev fallback.

The durable backend activates when a server+database are configured via env:

  OMEGAPRIME_SQL_SERVER       e.g. korenet-sql-san-prod.database.windows.net
  OMEGAPRIME_SQL_DATABASE     e.g. KoreNetProd
  OMEGAPRIME_SQL_DRIVER       default "ODBC Driver 18 for SQL Server"
  OMEGAPRIME_MSSQL_CONNECTION_STRING  (optional verbatim override)

Auth is Entra token-based — azure.identity.DefaultAzureCredential supplies a
database.windows.net token, passed to pyodbc via SQL_COPT_SS_ACCESS_TOKEN
(attrs_before). The same code path works locally (az CLI credential), under
AKS Workload Identity (projected token env vars), or via node managed
identity. No secrets are ever inlined; nothing falls back to SQL auth.

Set OMEGAPRIME_REQUIRE_MSSQL=1 to fail closed when no MSSQL is reachable —
required posture in production, where an in-memory fallback would silently
break the independence guarantee this service exists to provide.

Tokens expire (~1h) and connections drop, so get_connection() is rebuilt on
demand and callers should retry once through reset_connection() on pyodbc
errors — MssqlStore._q/_x already do.
"""

from __future__ import annotations

import os
import struct
import threading
from typing import Any, Optional

_CONN_STR = os.getenv("OMEGAPRIME_MSSQL_CONNECTION_STRING", "").strip()
_SERVER = os.getenv("OMEGAPRIME_SQL_SERVER", "").strip()
_DATABASE = os.getenv("OMEGAPRIME_SQL_DATABASE", "").strip()
_DRIVER = os.getenv("OMEGAPRIME_SQL_DRIVER",
                    "ODBC Driver 18 for SQL Server").strip()
_REQUIRE = os.getenv("OMEGAPRIME_REQUIRE_MSSQL", "").strip() in ("1", "true", "yes")

SQL_COPT_SS_ACCESS_TOKEN = 1256
_SCOPE = "https://database.windows.net/.default"

_lock = threading.Lock()
_conn: Optional[Any] = None
_failed = False


def mssql_configured() -> bool:
    return bool(_CONN_STR or (_SERVER and _DATABASE))


def _access_token_attrs() -> dict:
    """attrs_before carrying a fresh Entra token for the connection."""
    from azure.identity import DefaultAzureCredential

    token = DefaultAzureCredential().get_token(_SCOPE).token
    raw = token.encode("utf-16-le")
    return {SQL_COPT_SS_ACCESS_TOKEN: struct.pack(f"<I{len(raw)}s", len(raw), raw)}


def _build_connection_string() -> str:
    if _CONN_STR:
        return _CONN_STR
    return (
        f"Driver={{{_DRIVER}}};"
        f"Server=tcp:{_SERVER},1433;Database={_DATABASE};"
        "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
    )


def _require_failed(reason: str) -> None:
    raise RuntimeError(
        f"OMEGAPRIME_REQUIRE_MSSQL is set but {reason} — refusing to run "
        "without durable persistence.")


def get_connection() -> Optional[Any]:
    """Return a lazily-opened pyodbc connection, or None when unconfigured.

    pyodbc / azure-identity are imported lazily so the service runs without
    them in dev mode.
    """
    global _conn, _failed
    if not mssql_configured():
        if _REQUIRE:
            _require_failed("no MSSQL connection is configured")
        return None
    if _conn is not None:
        return _conn
    if _failed and not _REQUIRE:
        return None
    with _lock:
        if _conn is not None:
            return _conn
        try:
            import pyodbc

            attrs = {} if _CONN_STR else _access_token_attrs()
            _conn = pyodbc.connect(_build_connection_string(),
                                   attrs_before=attrs, autocommit=True)
            _conn.execute("SELECT 1")
            _failed = False
        except Exception:
            _conn = None
            _failed = True
            if _REQUIRE:
                raise
    return _conn


def reset_connection() -> None:
    """Drop the cached connection so the next call reconnects with a fresh
    token — called by the store when a query hits a pyodbc connection error."""
    global _conn
    with _lock:
        try:
            if _conn is not None:
                _conn.close()
        except Exception:
            pass
        _conn = None


def require_satisfied() -> None:
    """Fail-closed gate: raise when MSSQL is required but unavailable."""
    if _REQUIRE and get_connection() is None:
        _require_failed("no MSSQL connection is available")
