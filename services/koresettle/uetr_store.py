"""Durable UETR tenant-ownership + read-model store for koresettle.

OMEGA-777-V1.4 owner decision 3: the /payments/{uetr} tenant-isolation
boundary must survive pod restarts. The settlement engine is in-memory; this
module is the durable projection of every UETR-carrying instruction into SQL
Server (KORENET_SQL_CONNECTION_STRING_ODBC, Key Vault-backed).

Semantics:
- Rows are keyed by UETR and carry the tenant ownership claim recorded at
  initiation plus the masked read-model fields the lookup API returns.
- Writes are write-through upserts after successful engine mutations. A sync
  failure fails CLOSED in the safe direction: after a restart the record is
  hidden (404), never leaked across tenants.
- Reads are durable-first when provisioned. A configured-but-unreachable
  store makes the lookup fail closed (503), never silently fall back to
  memory. When no connection string is provisioned (dev/test), the caller
  uses the in-memory engine path and the response is honestly memory-scoped.

The SQL is intentionally portable (UPDATE-then-INSERT) so unit tests run
against sqlite3 while production uses pyodbc against SQL Server. The table
is created idempotently at startup; no migration framework is introduced.
"""

from __future__ import annotations

import os
import threading
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

TABLE = "koresettle_uetr_readmodel"

# SQL Server: idempotent creation guard. sqlite tests use CREATE IF NOT EXISTS.
_SQLSERVER_CREATE = f"""
IF OBJECT_ID(N'dbo.{TABLE}', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.{TABLE} (
        uetr NVARCHAR(36) NOT NULL PRIMARY KEY,
        tenant_id NVARCHAR(128) NOT NULL,
        settlement_id NVARCHAR(128) NOT NULL,
        state NVARCHAR(64) NOT NULL,
        terminal INT NOT NULL,
        currency NVARCHAR(3) NOT NULL,
        amount NVARCHAR(64) NOT NULL,
        corridor NVARCHAR(128) NOT NULL,
        rail NVARCHAR(128) NOT NULL,
        priority NVARCHAR(32) NOT NULL,
        debtor_masked NVARCHAR(64) NOT NULL,
        creditor_masked NVARCHAR(64) NOT NULL,
        created_at_utc NVARCHAR(40) NOT NULL,
        updated_at_utc NVARCHAR(40) NOT NULL
    )
END
"""

_SQLITE_CREATE = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    uetr TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    settlement_id TEXT NOT NULL,
    state TEXT NOT NULL,
    terminal INTEGER NOT NULL,
    currency TEXT NOT NULL,
    amount TEXT NOT NULL,
    corridor TEXT NOT NULL,
    rail TEXT NOT NULL,
    priority TEXT NOT NULL,
    debtor_masked TEXT NOT NULL,
    creditor_masked TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL
)
"""

_COLUMNS = (
    "uetr", "tenant_id", "settlement_id", "state", "terminal", "currency",
    "amount", "corridor", "rail", "priority", "debtor_masked",
    "creditor_masked", "created_at_utc", "updated_at_utc",
)


class UetrStoreError(Exception):
    """Durable store unreachable or inconsistent — callers fail closed (503)."""


class UetrStore:
    """Durable UETR read-model backed by a DB-API connection factory."""

    def __init__(self, connect: Callable[[], Any], *, sqlserver: bool) -> None:
        self._connect = connect
        self._sqlserver = sqlserver
        self._lock = threading.Lock()
        self._schema_ready = False

    @classmethod
    def from_env(cls) -> Optional["UetrStore"]:
        """Provision from env. Returns None when unprovisioned (dev/test mode)."""
        conn_str = (
            os.getenv("KORENET_SQL_CONNECTION_STRING_ODBC")
            or os.getenv("KORESETTLE_SQL_CONNECTION_STRING")
            or ""
        ).strip()
        if not conn_str:
            return None

        def connect() -> Any:
            import pyodbc  # lazy: absence of the driver is a provisioning error

            return pyodbc.connect(conn_str, timeout=10)

        return cls(connect, sqlserver=True)

    # ---------------------------------------------------------------- schema
    def ensure_schema(self) -> None:
        with self._lock:
            if self._schema_ready:
                return
            try:
                conn = self._connect()
                try:
                    cur = conn.cursor()
                    cur.execute(_SQLSERVER_CREATE if self._sqlserver else _SQLITE_CREATE)
                    conn.commit()
                finally:
                    conn.close()
            except Exception as exc:  # noqa: BLE001 - provisioning must fail closed
                raise UetrStoreError(f"schema provisioning failed: {exc}") from exc
            self._schema_ready = True

    # ---------------------------------------------------------------- writes
    def upsert(self, row: Dict[str, Any]) -> None:
        """Write-through upsert of one UETR read-model row."""
        self.ensure_schema()
        now = datetime.now(timezone.utc).isoformat()
        values = {col: row[col] for col in _COLUMNS if col in row}
        values["updated_at_utc"] = now
        values.setdefault("created_at_utc", now)
        try:
            with self._lock:
                conn = self._connect()
                try:
                    cur = conn.cursor()
                    cur.execute(
                        f"UPDATE {TABLE} SET "
                        + ", ".join(f"{c} = ?" for c in _COLUMNS if c != "uetr")
                        + " WHERE uetr = ?",
                        [values[c] for c in _COLUMNS if c != "uetr"] + [values["uetr"]],
                    )
                    if cur.rowcount == 0:
                        cur.execute(
                            f"INSERT INTO {TABLE} ({', '.join(_COLUMNS)}) VALUES ("
                            + ", ".join("?" for _ in _COLUMNS) + ")",
                            [values[c] for c in _COLUMNS],
                        )
                    conn.commit()
                finally:
                    conn.close()
        except UetrStoreError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise UetrStoreError(f"upsert failed: {exc}") from exc

    # ---------------------------------------------------------------- reads
    def lookup(self, uetr: str) -> List[Dict[str, Any]]:
        """All rows for a UETR (normally one; duplicates surface as 409 upstream)."""
        self.ensure_schema()
        try:
            conn = self._connect()
            try:
                cur = conn.cursor()
                cur.execute(
                    f"SELECT {', '.join(_COLUMNS)} FROM {TABLE} WHERE uetr = ?",
                    [uetr.lower()],
                )
                rows = cur.fetchall()
                return [dict(zip(_COLUMNS, [str(v) for v in row])) for row in rows]
            finally:
                conn.close()
        except UetrStoreError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise UetrStoreError(f"lookup failed: {exc}") from exc
