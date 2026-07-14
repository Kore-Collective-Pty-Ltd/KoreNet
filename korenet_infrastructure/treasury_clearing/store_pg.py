"""PostgreSQL-backed ledger store for the treasury clearing core.

Multi-replica-safe persistence for the treasury sub-ledger: movements are an
append-only table (INSERT only — never updated), and balances are derived on
read via SUM so they can never drift from the movement log. Every KoreNet pod
reads/writes the same Postgres, so there is no per-pod divergence for the ledger.

Selection: :func:`build_ledger_store` returns the Postgres store when
``KORENET_PG_CONNECTION_STRING`` is set AND ``psycopg2`` is importable; otherwise
it returns the in-memory :class:`~korenet_infrastructure.treasury_clearing.store.LedgerStore`
(dev / test / single-replica). In production the in-memory fallback is refused
unless ``KORENET_DEV_VOLATILE`` is explicitly set.

NOTE: the ledger is only one part of the treasury state. The clearing-instruction,
settlement-queue and exception state still live in-memory on the orchestrator, so
a fully multi-replica treasury deployment also requires persisting those. Until
that is done, the treasury router should stay behind ``KORENET_TREASURY_CLEARING_ENABLED``
(default off) in multi-replica production.
"""

from __future__ import annotations

import logging
import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .money import Money
from .store import LedgerStore, MovementRecord

logger = logging.getLogger("KoreNet.TreasuryClearing.LedgerStorePG")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS treasury_clearing_movements (
    movement_id    TEXT PRIMARY KEY,
    correlation_id TEXT NOT NULL,
    uetr           TEXT NOT NULL,
    account_id     TEXT NOT NULL,
    domain         TEXT NOT NULL,
    direction      TEXT NOT NULL CHECK (direction IN ('DEBIT','CREDIT')),
    amount_minor   BIGINT NOT NULL CHECK (amount_minor >= 0),
    currency       TEXT NOT NULL,
    flow_type      TEXT NOT NULL,
    clearing_id    TEXT NOT NULL,
    stage          TEXT NOT NULL,
    posted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_tc_mv_acct ON treasury_clearing_movements(account_id, currency);
CREATE INDEX IF NOT EXISTS idx_tc_mv_clearing ON treasury_clearing_movements(clearing_id);
CREATE INDEX IF NOT EXISTS idx_tc_mv_uetr ON treasury_clearing_movements(uetr);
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


class LedgerBackendUnavailable(RuntimeError):
    """Raised when a durable ledger backend is required but unavailable (fail closed)."""


class PostgresLedgerStore:
    """Postgres-backed, multi-replica-safe implementation of the ledger interface.

    Uses a thread-safe connection pool. Balances are derived via SUM on read, so
    the stored movement log is the single source of truth (no balance drift).
    """

    def __init__(self, connection_string: Optional[str] = None, *, minconn: int = 1, maxconn: int = 8) -> None:
        import psycopg2  # imported here so the module imports without psycopg2
        from psycopg2 import pool as pg_pool

        self._connection_string = connection_string or _pg_connection_string()
        if not self._connection_string:
            raise LedgerBackendUnavailable("no PostgreSQL connection string configured")
        self._lock = threading.RLock()
        self._pool = pg_pool.ThreadedConnectionPool(
            minconn, maxconn, dsn=self._connection_string
        )
        self._psycopg2 = psycopg2
        self._ensure_schema()

    # ── connection helpers ──────────────────────────────────────────────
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

    # ── writes ──────────────────────────────────────────────────────────
    def post_movement(
        self,
        *,
        correlation_id: str,
        uetr: str,
        account_id: str,
        domain: str,
        direction: str,
        amount: Money,
        flow_type: str,
        clearing_id: str,
        stage: str,
    ) -> MovementRecord:
        if direction not in ("DEBIT", "CREDIT"):
            raise ValueError(f"invalid direction '{direction}'")
        record = MovementRecord(
            movement_id=uuid.uuid4().hex,
            correlation_id=correlation_id,
            uetr=uetr,
            account_id=account_id,
            domain=domain,
            direction=direction,
            amount_minor=amount.minor,
            currency=amount.currency,
            flow_type=flow_type,
            clearing_id=clearing_id,
            stage=stage,
        )
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO treasury_clearing_movements
                      (movement_id, correlation_id, uetr, account_id, domain,
                       direction, amount_minor, currency, flow_type, clearing_id, stage)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        record.movement_id, record.correlation_id, record.uetr,
                        record.account_id, record.domain, record.direction,
                        record.amount_minor, record.currency, record.flow_type,
                        record.clearing_id, record.stage,
                    ),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._put_conn(conn)
        return record

    # ── reads ───────────────────────────────────────────────────────────
    def balance(self, account_id: str, currency: str) -> Money:
        currency = currency.upper()
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT COALESCE(SUM(
                        CASE WHEN direction='CREDIT' THEN amount_minor ELSE -amount_minor END
                    ), 0)
                    FROM treasury_clearing_movements
                    WHERE account_id=%s AND currency=%s
                    """,
                    (account_id, currency),
                )
                (minor,) = cur.fetchone()
        finally:
            self._put_conn(conn)
        return Money(int(minor), currency)

    def all_balances(self) -> Dict[str, Money]:
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT account_id, currency, COALESCE(SUM(
                        CASE WHEN direction='CREDIT' THEN amount_minor ELSE -amount_minor END
                    ), 0)
                    FROM treasury_clearing_movements
                    GROUP BY account_id, currency
                    """
                )
                rows = cur.fetchall()
        finally:
            self._put_conn(conn)
        return {acct: Money(int(minor), cur) for acct, cur, minor in rows}

    def movements(
        self,
        *,
        account_id: Optional[str] = None,
        clearing_id: Optional[str] = None,
        uetr: Optional[str] = None,
    ) -> List[MovementRecord]:
        clauses: List[str] = []
        params: List[object] = []
        if account_id is not None:
            clauses.append("account_id=%s")
            params.append(account_id)
        if clearing_id is not None:
            clauses.append("clearing_id=%s")
            params.append(clearing_id)
        if uetr is not None:
            clauses.append("uetr=%s")
            params.append(uetr)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT movement_id, correlation_id, uetr, account_id, domain,
                           direction, amount_minor, currency, flow_type, clearing_id,
                           stage, posted_at
                    FROM treasury_clearing_movements{where}
                    ORDER BY posted_at ASC, movement_id ASC
                    """,
                    tuple(params),
                )
                rows = cur.fetchall()
        finally:
            self._put_conn(conn)
        out: List[MovementRecord] = []
        for r in rows:
            out.append(
                MovementRecord(
                    movement_id=r[0], correlation_id=r[1], uetr=r[2], account_id=r[3],
                    domain=r[4], direction=r[5], amount_minor=int(r[6]), currency=r[7],
                    flow_type=r[8], clearing_id=r[9], stage=r[10],
                    posted_at=r[11].isoformat() if hasattr(r[11], "isoformat") else str(r[11]),
                )
            )
        return out

    def close(self) -> None:
        with self._lock:
            if self._pool is not None:
                self._pool.closeall()


def build_ledger_store():
    """Return the appropriate ledger store for the environment.

    * PostgreSQL when a connection string is configured AND psycopg2 is available;
    * in-memory :class:`LedgerStore` otherwise (dev / test / single-replica).

    In production the in-memory fallback is refused unless KORENET_DEV_VOLATILE=1
    (fail closed — we do not silently run a payments sub-ledger in volatile memory).
    """
    override = os.environ.get("KORENET_TREASURY_LEDGER_BACKEND", "").strip().lower()
    conn = _pg_connection_string()

    if override == "memory":
        return LedgerStore()
    if override == "postgres" or (conn and _psycopg2_available()):
        try:
            return PostgresLedgerStore(conn)
        except Exception as exc:  # fail closed in production
            logger.error("Postgres ledger store init failed: %s", exc)
            if _is_production() and not _volatile_allowed():
                raise LedgerBackendUnavailable(
                    f"Postgres ledger store required in production but unavailable: {exc}"
                ) from exc
            logger.warning("falling back to in-memory ledger store (non-production)")
            return LedgerStore()

    if _is_production() and not _volatile_allowed():
        raise LedgerBackendUnavailable(
            "durable Postgres ledger store required in production "
            "(set KORENET_PG_CONNECTION_STRING) or KORENET_DEV_VOLATILE=1 for dev"
        )
    return LedgerStore()
