"""K-ALEF persistence wiring — MSSQL primary, in-memory dev fallback.

Identical activation model to omegaprime/db.py: durable MSSQL via Entra
token auth (DefaultAzureCredential → SQL_COPT_SS_ACCESS_TOKEN), env-driven:

  KALEF_SQL_SERVER       e.g. korenet-sql-san-prod.database.windows.net
  KALEF_SQL_DATABASE     e.g. KoreNetProd
  KALEF_SQL_DRIVER       default "ODBC Driver 18 for SQL Server"
  KALEF_MSSQL_CONNECTION_STRING  (optional verbatim override)

Set KALEF_REQUIRE_MSSQL=1 to fail closed without durable persistence —
required in production so the learning loop never silently runs on
ephemeral memory.
"""

from __future__ import annotations

import os
import struct
import threading
from typing import Any, Optional

_CONN_STR = os.getenv("KALEF_MSSQL_CONNECTION_STRING", "").strip()
_SERVER = os.getenv("KALEF_SQL_SERVER", "").strip()
_DATABASE = os.getenv("KALEF_SQL_DATABASE", "").strip()
_DRIVER = os.getenv("KALEF_SQL_DRIVER", "ODBC Driver 18 for SQL Server").strip()
_REQUIRE = os.getenv("KALEF_REQUIRE_MSSQL", "").strip() in ("1", "true", "yes")

SQL_COPT_SS_ACCESS_TOKEN = 1256
_SCOPE = "https://database.windows.net/.default"

_lock = threading.Lock()
_conn: Optional[Any] = None
_failed = False


def mssql_configured() -> bool:
    return bool(_CONN_STR or (_SERVER and _DATABASE))


def _access_token_attrs() -> dict:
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
        f"KALEF_REQUIRE_MSSQL is set but {reason} — refusing to run "
        "without durable persistence."
    )


def get_connection() -> Optional[Any]:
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
            _conn = pyodbc.connect(
                _build_connection_string(), attrs_before=attrs, autocommit=True
            )
            _conn.execute("SELECT 1")
            _failed = False
        except Exception:
            _conn = None
            _failed = True
            if _REQUIRE:
                raise
    return _conn


def reset_connection() -> None:
    global _conn
    with _lock:
        try:
            if _conn is not None:
                _conn.close()
        except Exception:
            pass
        _conn = None


def require_satisfied() -> None:
    if _REQUIRE and get_connection() is None:
        _require_failed("no MSSQL connection is available")
