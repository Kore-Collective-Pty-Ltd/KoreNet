"""Pluggable persistence for the settlement queue.

Symmetric follow-up to ``instruction_store.py``: the
:class:`~korenet_infrastructure.treasury_clearing.queue.SettlementQueueEngine`
holds each :class:`QueueEntry` through this store instead of a private dict, so
the queue survives restarts and is visible across replicas.

* :class:`InMemoryQueueStore` — dict + monotonic counter + ``RLock``; the
  behaviour the engine had inline. Default for dev / test / single-replica.
* :class:`PostgresQueueStore` — a shared table; ``seq`` comes from a Postgres
  sequence so FIFO priority ordering is globally consistent, and ``lock()`` takes
  a ``SELECT … FOR UPDATE`` row lock for the release read-modify-write.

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
CREATE SEQUENCE IF NOT EXISTS treasury_settlement_queue_seq;
CREATE TABLE IF NOT EXISTS treasury_settlement_queue (
    clearing_id  TEXT PRIMARY KEY,
    seq          BIGINT NOT NULL,
    status       TEXT NOT NULL,
    doc          JSONB NOT NULL,
    enqueued_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_tc_queue_status ON treasury_settlement_queue(status);
CREATE INDEX IF NOT EXISTS idx_tc_queue_seq ON treasury_settlement_queue(seq);
"""


def _pg_connection_string() -> str:
    for var in (
        "KORENET_PG_CONNECTION_STRING",
        "POSTGRES_CONNECTION_STRING",
        "AZURE_POSTGRESQL_CONNECTION_STRING",
        "DATABASE_CONNECTION_STRING",
    ):
        val = os.environ.get(var, "").strip()
        if val and "${" not in val:
            return val
    return ""


def _psycopg2_available() -> bool:
    try:
        import psycopg2  # noqa: F401

        return True
    except ImportError:
        return False


def _is_production() -> bool:
    env = os.environ.get("ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")).lower()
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


class PostgresQueueStore:
    """Postgres-backed, multi-replica-safe settlement-queue store."""

    def __init__(self, connection_string: Optional[str] = None, *, minconn: int = 1, maxconn: int = 8) -> None:
        import psycopg2  # imported here so the module imports without psycopg2
        from psycopg2 import pool as pg_pool

        self._connection_string = connection_string or _pg_connection_string()
        if not self._connection_string:
            raise QueueBackendUnavailable("no PostgreSQL connection string configured")
        self._guard = threading.RLock()
        self._pool = pg_pool.ThreadedConnectionPool(minconn, maxconn, dsn=self._connection_string)
        self._psycopg2 = psycopg2
        self._ensure_schema()

    def _get_conn(self):
        return self._pool.getconn()

    def _put_conn(self, conn) -> None:
        self._pool.putconn(conn)

    def _ensure_schema(self) -> None:
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(_SCHEMA)
            conn.commit()
        finally:
            self._put_conn(conn)

    @staticmethod
    def _hydrate(doc: dict) -> "QueueEntry":
        from .queue import QueueEntry

        return QueueEntry.from_dict(doc)

    def add(self, entry: "QueueEntry") -> "QueueEntry":
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT nextval('treasury_settlement_queue_seq')")
                (seq,) = cur.fetchone()
                entry.seq = int(seq)
                cur.execute(
                    """
                    INSERT INTO treasury_settlement_queue (clearing_id, seq, status, doc)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (clearing_id) DO UPDATE
                      SET seq=EXCLUDED.seq, status=EXCLUDED.status,
                          doc=EXCLUDED.doc, updated_at=NOW()
                    """,
                    (entry.clearing_id, entry.seq, entry.status.value, json.dumps(entry.to_dict())),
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
                    "SELECT doc FROM treasury_settlement_queue WHERE clearing_id=%s",
                    (clearing_id,),
                )
                row = cur.fetchone()
        finally:
            self._put_conn(conn)
        if row is None:
            return None
        doc = row[0] if isinstance(row[0], dict) else json.loads(row[0])
        return self._hydrate(doc)

    def save(self, entry: "QueueEntry") -> None:
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE treasury_settlement_queue
                    SET status=%s, doc=%s, updated_at=NOW()
                    WHERE clearing_id=%s
                    """,
                    (entry.status.value, json.dumps(entry.to_dict()), entry.clearing_id),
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
                cur.execute("SELECT doc FROM treasury_settlement_queue ORDER BY seq ASC")
                rows = cur.fetchall()
        finally:
            self._put_conn(conn)
        out: "List[QueueEntry]" = []
        for (raw,) in rows:
            doc = raw if isinstance(raw, dict) else json.loads(raw)
            out.append(self._hydrate(doc))
        return out

    @contextmanager
    def lock(self, clearing_id: str) -> "Iterator[Optional[QueueEntry]]":
        """Row-locked read-modify-write; persists mutations on clean exit."""
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT doc FROM treasury_settlement_queue WHERE clearing_id=%s FOR UPDATE",
                    (clearing_id,),
                )
                row = cur.fetchone()
                entry = None
                if row is not None:
                    doc = row[0] if isinstance(row[0], dict) else json.loads(row[0])
                    entry = self._hydrate(doc)
                yield entry
                if entry is not None:
                    cur.execute(
                        """
                        UPDATE treasury_settlement_queue
                        SET status=%s, doc=%s, updated_at=NOW()
                        WHERE clearing_id=%s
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
            if self._pool is not None:
                self._pool.closeall()


def build_queue_store():
    """Return the appropriate settlement-queue store for the environment.

    PostgreSQL when a connection string is configured AND psycopg2 is available;
    in-memory otherwise. In production the in-memory fallback is refused unless
    ``KORENET_DEV_VOLATILE=1`` (fail closed — mirrors the ledger / instruction stores).
    """
    override = os.environ.get("KORENET_TREASURY_QUEUE_BACKEND", "").strip().lower()
    conn = _pg_connection_string()

    if override == "memory":
        return InMemoryQueueStore()
    if override == "postgres" or (conn and _psycopg2_available()):
        try:
            return PostgresQueueStore(conn)
        except Exception as exc:  # fail closed in production
            logger.error("Postgres queue store init failed: %s", exc)
            if _is_production() and not _volatile_allowed():
                raise QueueBackendUnavailable(
                    f"Postgres queue store required in production but unavailable: {exc}"
                ) from exc
            logger.warning("falling back to in-memory queue store (non-production)")
            return InMemoryQueueStore()

    if _is_production() and not _volatile_allowed():
        raise QueueBackendUnavailable(
            "durable Postgres queue store required in production "
            "(set KORENET_PG_CONNECTION_STRING) or KORENET_DEV_VOLATILE=1 for dev"
        )
    return InMemoryQueueStore()
