"""Shared MSSQL connection helper for vault runbooks (post-cutover).

The only write target is Azure SQL (KoreNetProd on korenet-sql-san-prod).
Connections authenticate with an AAD access token resolved through
azure-identity (Workload Identity inside the executor pod) — no password is
required or accepted, and PostgreSQL DSNs are deliberately not honoured.

Fail-closed: raises SystemExit when no MSSQL connection string is resolvable.
"""

from __future__ import annotations

import contextlib
import os
import re
import struct

SQL_SCOPE = "https://database.windows.net/.default"
_TOKEN_ATTR = 1256  # SQL_COPT_SS_ACCESS_TOKEN
_DRIVERS = ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server")


def connection_string() -> str:
    """Resolve the MSSQL connection string from the environment."""
    for var in ("KORENET_SQL_CONNECTION_STRING", "KORENET_VAULT_DB_DSN"):
        value = os.environ.get(var, "").strip()
        if value and re.search(
            r"(?i)(database\.windows\.net|^server\s*=\s*tcp:)", value
        ):
            return value
    raise SystemExit(
        "FAIL-CLOSED: no MSSQL connection string resolvable "
        "(KORENET_SQL_CONNECTION_STRING / KORENET_VAULT_DB_DSN must be an "
        "Azure SQL connection string)"
    )


def connect(autocommit: bool = False):
    """Open a token-authenticated pyodbc connection to Azure SQL."""
    import pyodbc
    from azure.identity import DefaultAzureCredential

    cs = connection_string()
    # Token auth is injected below; strip credential/Authentication directives
    # so the driver never falls back to a password path.
    cs = re.sub(r"(?i)Authentication\s*=\s*[^;]*;?", "", cs)
    cs = re.sub(r"(?i)(User\s*Id|UID|UserID)\s*=\s*[^;]*;?", "", cs)
    cs = re.sub(r"(?i)(Password|PWD)\s*=\s*[^;]*;?", "", cs)
    # ODBC 17/18 take yes/no for Encrypt and TrustServerCertificate
    for key in ("Encrypt", "TrustServerCertificate"):
        cs = re.sub(
            rf"(?i)({key}\s*=\s*)(True|False)",
            lambda m: m.group(1) + ("yes" if m.group(2).lower() == "true" else "no"),
            cs,
        )

    installed = {d.lower() for d in pyodbc.drivers()}
    driver = next((d for d in _DRIVERS if d.lower() in installed), None)
    if driver is None:
        raise SystemExit(
            "FAIL-CLOSED: no Microsoft ODBC Driver for SQL Server installed"
        )

    token = DefaultAzureCredential().get_token(SQL_SCOPE).token
    exptoken = b"".join(bytes([b, 0]) for b in token.encode())
    return pyodbc.connect(
        f"Driver={{{driver}}};{cs}",
        attrs_before={
            _TOKEN_ATTR: struct.pack(f"<i{len(exptoken)}s", len(exptoken), exptoken)
        },
        autocommit=autocommit,
        timeout=30,
    )


@contextlib.contextmanager
def transaction(conn):
    """Yield a cursor inside a commit/rollback boundary (pyodbc has no
    context-manager transactions like psycopg2)."""
    cur = conn.cursor()
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
