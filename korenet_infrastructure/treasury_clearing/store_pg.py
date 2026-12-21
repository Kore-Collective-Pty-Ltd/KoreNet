"""Azure SQL-backed ledger store for the treasury clearing core.

Multi-replica-safe persistence for the treasury sub-ledger: movements are an
append-only table (INSERT only — never updated), and balances are derived on
read via SUM so they can never drift from the movement log. Every KoreNet pod
reads/writes the same Azure SQL database, so there is no per-pod divergence for
the ledger.

(PostgreSQL has been retired repo-wide; the ``store_pg`` module name is kept
because existing callers import ``from .store_pg import build_ledger_store``.)

Selection: :func:`build_ledger_store` returns the SQL store when a SQL
connection string is configured AND ``pyodbc`` is importable; otherwise it
returns the in-memory
:class:`~korenet_infrastructure.treasury_clearing.store.LedgerStore`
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

logger = logging.getLogger("KoreNet.TreasuryClearing.LedgerStoreSQL")

_SCHEMA = """
IF OBJECT_ID(N'treasury_clearing_movements', N'U') IS NULL
CREATE TABLE treasury_clearing_movements (
    movement_id    NVARCHAR(450) NOT NULL PRIMARY KEY,
    correlation_id NVARCHAR(256) NOT NULL,
    uetr           NVARCHAR(256) NOT NULL,
    account_id     NVARCHAR(256) NOT NULL,
    domain         NVARCHAR(128) NOT NULL,
    direction      NVARCHAR(8) NOT NULL CHECK (direction IN ('DEBIT','CREDIT')),
    amount_minor   BIGINT NOT NULL CHECK (amount_minor >= 0),
    currency       NVARCHAR(16) NOT NULL,
    flow_type      NVARCHAR(128) NOT NULL,
    clearing_id    NVARCHAR(450) NOT NULL,
    stage          NVARCHAR(128) NOT NULL,
    posted_at      DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tc_mv_acct' AND object_id = OBJECT_ID(N'treasury_clearing_movements'))
    CREATE INDEX idx_tc_mv_acct ON treasury_clearing_movements(account_id, currency);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tc_mv_clearing' AND object_id = OBJECT_ID(N'treasury_clearing_movements'))
    CREATE INDEX idx_tc_mv_clearing ON treasury_clearing_movements(clearing_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tc_mv_uetr' AND object_id = OBJECT_ID(N'treasury_clearing_movements'))
    CREATE INDEX idx_tc_mv_uetr ON treasury_clearing_movements(uetr);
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
    env = os.environ.get("ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def _volatile_allowed() -> bool:
    return os.environ.get("KORENET_DEV_VOLATILE", "").lower() in ("1", "true", "yes")


class LedgerBackendUnavailable(RuntimeError):
    """Raised when a durable ledger backend is required but unavailable (fail closed)."""


class SqlLedgerStore:
    """Azure SQL-backed, multi-replica-safe implementation of the ledger interface.

    Balances are derived via SUM on read, so the stored movement log is the
    single source of truth (no balance drift).
    """

    def __init__(self, connection_string: Optional[str] = None, *, minconn: int = 1, maxconn: int = 8) -> None:
        # minconn/maxconn kept for signature compatibility — connection reuse is
        # handled by the ODBC driver's built-in connection pooling.
        self._connection_string = connection_string or _sql_connection_string()
        if not self._connection_string:
            raise LedgerBackendUnavailable("no SQL connection string configured")
        self._lock = threading.RLock()
        self._ensure_schema()

    # ── connection helpers ──────────────────────────────────────────────
    def _get_conn(self):
        from korenet_infrastructure.persistence.sync_ledger_schema import (
            pyodbc_connect,
        )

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
                    VALUES (?,?,?,?,?,?,?,?,?,?,?)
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
                    WHERE account_id=? AND currency=?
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
            clauses.append("account_id=?")
            params.append(account_id)
        if clearing_id is not None:
            clauses.append("clearing_id=?")
            params.append(clearing_id)
        if uetr is not None:
            clauses.append("uetr=?")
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
            pass  # per-operation connections; nothing pooled to close


# Backwards-compatible alias (PostgreSQL-era public name).
PostgresLedgerStore = SqlLedgerStore


def build_ledger_store():
    """Return the appropriate ledger store for the environment.

    * Azure SQL when a connection string is configured AND pyodbc is available;
    * in-memory :class:`LedgerStore` otherwise (dev / test / single-replica).

    In production the in-memory fallback is refused unless KORENET_DEV_VOLATILE=1
    (fail closed — we do not silently run a payments sub-ledger in volatile memory).
    """
    override = os.environ.get("KORENET_TREASURY_LEDGER_BACKEND", "").strip().lower()
    conn = _sql_connection_string()

    if override == "memory":
        return LedgerStore()
    if override in ("postgres", "mssql", "sql", "sqlserver") or (conn and _pyodbc_available()):
        try:
            return SqlLedgerStore(conn)
        except Exception as exc:  # fail closed in production
            logger.error("SQL ledger store init failed: %s", exc)
            if _is_production() and not _volatile_allowed():
                raise LedgerBackendUnavailable(
                    f"SQL ledger store required in production but unavailable: {exc}"
                ) from exc
            logger.warning("falling back to in-memory ledger store (non-production)")
            return LedgerStore()

    if _is_production() and not _volatile_allowed():
        raise LedgerBackendUnavailable(
            "durable SQL ledger store required in production "
            "(set KORENET_SQL_CONNECTION_STRING) or KORENET_DEV_VOLATILE=1 for dev"
        )
    return LedgerStore()
