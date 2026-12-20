"""Pluggable persistence for the settlement queue.

Symmetric follow-up to ``instruction_store.py``: the
:class:`~korenet_infrastructure.treasury_clearing.queue.SettlementQueueEngine`
holds each :class:`QueueEntry` through this store instead of a private dict, so
the queue survives restarts and is visible across replicas.

* :class:`InMemoryQueueStore` — dict + monotonic counter + ``RLock``; the
  behaviour the engine had inline. Default for dev / test / single-replica.
* :class:`SqlQueueStore` — a shared Azure SQL table; ``seq`` comes from a SQL
  ``SEQUENCE`` so FIFO priority ordering is globally consistent, and ``lock()``
  takes an ``UPDLOCK, HOLDLOCK`` row lock for the release read-modify-write.

MONEY SAFETY is already guaranteed by the instruction store's row-locked
transitions (a racing release fails closed in ``ClearingControlOrchestrator``);
persisting the queue additionally keeps entry *status* consistent across replicas
and durable across restarts. Selection via :func:`build_queue_store` uses the
same fail-closed production contract as the ledger / instruction stores.
"""

from __future__ import annotations

import itertools
import json
import logging
import os
import threading
from contextlib import contextmanager
from typing import TYPE_CHECKING, Iterator, List, Optional

if TYPE_CHECKING:
    from .queue import QueueEntry

logger = logging.getLogger("KoreNet.TreasuryClearing.QueueStore")

_SCHEMA = """
IF NOT EXISTS (SELECT 1 FROM sys.sequences WHERE name = N'treasury_settlement_queue_seq')
    CREATE SEQUENCE treasury_settlement_queue_seq AS BIGINT START WITH 1;
IF OBJECT_ID(N'treasury_settlement_queue', N'U') IS NULL
CREATE TABLE treasury_settlement_queue (
    clearing_id  NVARCHAR(450) NOT NULL PRIMARY KEY,
    seq          BIGINT NOT NULL,
    status       NVARCHAR(64) NOT NULL,
    doc          NVARCHAR(MAX) NOT NULL,
    enqueued_at  DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at   DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tc_queue_status' AND object_id = OBJECT_ID(N'treasury_settlement_queue'))
    CREATE INDEX idx_tc_queue_status ON treasury_settlement_queue(status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tc_queue_seq' AND object_id = OBJECT_ID(N'treasury_settlement_queue'))
    CREATE INDEX idx_tc_queue_seq ON treasury_settlement_queue(seq);
"""


def _sql_connection_string() -> str:
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        resolve_sql_connection_string,
    )

    val = resolve_sql_connection_string().strip()
    if val and "${" not in val:
        return val
    return ""


def _pyodbc_available() -> bool:
    try:
        import pyodbc  # noqa: F401

        return True
    except ImportError:
        return False


def _is_production() -> bool:
    env = os.environ.get(
        "ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")
    ).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def _volatile_allowed() -> bool:
    return os.environ.get("KORENET_DEV_VOLATILE", "").lower() in ("1", "true", "yes")


class QueueBackendUnavailable(RuntimeError):
    """Raised when a durable queue backend is required but unavailable (fail closed)."""


class InMemoryQueueStore:
    """Single-process settlement-queue store — the engine's original behaviour."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._entries: "dict[str, QueueEntry]" = {}
        self._seq = itertools.count(1)

    def add(self, entry: "QueueEntry") -> "QueueEntry":
        with self._lock:
            if entry.seq == 0:
                entry.seq = next(self._seq)
            self._entries[entry.clearing_id] = entry
            return entry

    def get(self, clearing_id: str) -> "Optional[QueueEntry]":
        with self._lock:
            return self._entries.get(clearing_id)

    def save(self, entry: "QueueEntry") -> None:
        with self._lock:
            self._entries[entry.clearing_id] = entry

    def list(self) -> "List[QueueEntry]":
        with self._lock:
            return list(self._entries.values())

    @contextmanager
    def lock(self, clearing_id: str) -> "Iterator[Optional[QueueEntry]]":
        with self._lock:
            yield self._entries.get(clearing_id)

    def close(self) -> None:
        pass


class SqlQueueStore:
    """Azure SQL-backed, multi-replica-safe settlement-queue store."""

    def __init__(
        self,
        connection_string: Optional[str] = None,
        *,
        minconn: int = 1,
        maxconn: int = 8,
    ) -> None:
        # minconn/maxconn kept for signature compatibility — connection reuse is
        # handled by the ODBC driver's built-in connection pooling.
        self._connection_string = connection_string or _sql_connection_string()
        if not self._connection_string:
            raise QueueBackendUnavailable("no SQL connection string configured")
        self._guard = threading.RLock()
        self._ensure_schema()

    def _get_conn(self):
        from korenet_infrastructure.persistence.sync_ledger_schema import pyodbc_connect

        return pyodbc_connect(self._connection_string)

    def _put_conn(self, conn) -> None:
        try:
            conn.close()
        except Exception:  # noqa: BLE001 - returning to the ODBC pool is best-effort
            pass

    def _ensure_schema(self) -> None:
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(_SCHEMA)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._put_conn(conn)

    @staticmethod
    def _hydrate(doc: dict) -> "QueueEntry":
        from .queue import QueueEntry

        return QueueEntry.from_dict(doc)

    @staticmethod
    def _doc(raw) -> dict:
        return raw if isinstance(raw, dict) else json.loads(raw)

    def add(self, entry: "QueueEntry") -> "QueueEntry":
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT NEXT VALUE FOR treasury_settlement_queue_seq")
                (seq,) = cur.fetchone()
                entry.seq = int(seq)
                cur.execute(
                    """
                    MERGE treasury_settlement_queue WITH (HOLDLOCK) AS target
                    USING (SELECT ? AS clearing_id) AS source
                       ON target.clearing_id = source.clearing_id
                    WHEN MATCHED THEN UPDATE
                        SET seq=?, status=?, doc=?, updated_at=SYSUTCDATETIME()
                    WHEN NOT MATCHED THEN INSERT
                        (clearing_id, seq, status, doc)
                        VALUES (?, ?, ?, ?);
                    """,
                    (
                        entry.clearing_id,
                        entry.seq,
                        entry.status.value,
                        json.dumps(entry.to_dict()),
                        entry.clearing_id,
                        entry.seq,
                        entry.status.value,
                        json.dumps(entry.to_dict()),
                    ),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._put_conn(conn)
        return entry

    def get(self, clearing_id: str) -> "Optional[QueueEntry]":
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT doc FROM treasury_settlement_queue WHERE clearing_id=?",
                    (clearing_id,),
                )
                row = cur.fetchone()
        finally:
            self._put_conn(conn)
        if row is None:
            return None
        return self._hydrate(self._doc(row[0]))

    def save(self, entry: "QueueEntry") -> None:
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE treasury_settlement_queue
                    SET status=?, doc=?, updated_at=SYSUTCDATETIME()
                    WHERE clearing_id=?
                    """,
                    (
                        entry.status.value,
                        json.dumps(entry.to_dict()),
                        entry.clearing_id,
                    ),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._put_conn(conn)

    def list(self) -> "List[QueueEntry]":
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT doc FROM treasury_settlement_queue ORDER BY seq ASC"
                )
                rows = cur.fetchall()
        finally:
            self._put_conn(conn)
        return [self._hydrate(self._doc(raw)) for (raw,) in rows]

    @contextmanager
    def lock(self, clearing_id: str) -> "Iterator[Optional[QueueEntry]]":
        """Row-locked read-modify-write; persists mutations on clean exit."""
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT doc FROM treasury_settlement_queue WITH (UPDLOCK, HOLDLOCK) WHERE clearing_id=?",
                    (clearing_id,),
                )
                row = cur.fetchone()
                entry = None
                if row is not None:
                    entry = self._hydrate(self._doc(row[0]))
                yield entry
                if entry is not None:
                    cur.execute(
                        """
                        UPDATE treasury_settlement_queue
                        SET status=?, doc=?, updated_at=SYSUTCDATETIME()
                        WHERE clearing_id=?
                        """,
                        (entry.status.value, json.dumps(entry.to_dict()), clearing_id),
                    )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._put_conn(conn)

    def close(self) -> None:
        with self._guard:
            pass  # per-operation connections; nothing pooled to close


def build_queue_store():
    """Return the appropriate settlement-queue store for the environment.

    Azure SQL when a connection string is configured AND pyodbc is available;
    in-memory otherwise. In production the in-memory fallback is refused unless
    ``KORENET_DEV_VOLATILE=1`` (fail closed — mirrors the ledger / instruction stores).
    """
    override = os.environ.get("KORENET_TREASURY_QUEUE_BACKEND", "").strip().lower()
    conn = _sql_connection_string()

    if override == "memory":
        return InMemoryQueueStore()
    if override in ("postgres", "postgresql"):
        raise QueueBackendUnavailable(
            "PostgreSQL treasury backends are retired; use sqlserver"
        )
    if override in ("mssql", "sql", "sqlserver") or (conn and _pyodbc_available()):
        try:
            return SqlQueueStore(conn)
        except Exception as exc:  # fail closed in production
            logger.error("SQL queue store init failed: %s", exc)
            if _is_production() and not _volatile_allowed():
                raise QueueBackendUnavailable(
                    f"SQL queue store required in production but unavailable: {exc}"
                ) from exc
            logger.warning("falling back to in-memory queue store (non-production)")
            return InMemoryQueueStore()

    if _is_production() and not _volatile_allowed():
        raise QueueBackendUnavailable(
            "durable SQL queue store required in production "
            "(set KORENET_SQL_CONNECTION_STRING) or KORENET_DEV_VOLATILE=1 for dev"
        )
    return InMemoryQueueStore()
