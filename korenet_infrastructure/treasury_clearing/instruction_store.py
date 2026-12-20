"""Pluggable persistence for the clearing-instruction state machine.

The :class:`~korenet_infrastructure.treasury_clearing.clearing.ClearingControlOrchestrator`
holds each :class:`ClearingInstruction` through this store instead of a private
dict, so the state machine can be made multi-replica-safe without changing the
orchestrator's semantics.

Two implementations, selected by :func:`build_instruction_store` with the same
fail-closed production contract as the ledger store:

* :class:`InMemoryInstructionStore` — a single ``RLock`` + dict; byte-for-byte the
  behaviour the orchestrator had inline. Default for dev / test / single-replica.
* :class:`SqlInstructionStore` — every pod reads/writes the same Azure SQL
  table, and ``lock()`` takes an ``UPDLOCK, HOLDLOCK`` row lock held for the
  whole read-modify-write. That serialisation is what prevents two replicas from
  both driving the same instruction ``CLEARED → SETTLED`` (a double-book /
  double-spend); the second replica blocks until the first commits, then
  re-reads the new state and the orchestrator's state-machine guard refuses it.

CONCURRENCY NOTE: ledger movements are written through the *separate* SQL
ledger store, so instruction-state and ledger writes are not one transaction.
That is acceptable because the instruction row lock is held across ``settle()``,
serialising settles per ``clearing_id``, and ``post()`` re-asserts the clearing
zero-balance invariant from the ledger (the reconciliation safety net) — the same
source-of-truth model the in-memory version already relied on. Enabling the
SQL path for multi-replica still requires real-Azure-SQL integration testing;
until then keep the treasury router behind ``KORENET_TREASURY_CLEARING_ENABLED``.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from contextlib import contextmanager
from typing import TYPE_CHECKING, Dict, Iterator, List, Optional

if (
    TYPE_CHECKING
):  # avoid a runtime import cycle (clearing.py imports nothing from here at module load)
    from .clearing import ClearingInstruction, ClearingState

logger = logging.getLogger("KoreNet.TreasuryClearing.InstructionStore")

_SCHEMA = """
IF OBJECT_ID(N'treasury_clearing_instructions', N'U') IS NULL
CREATE TABLE treasury_clearing_instructions (
    clearing_id  NVARCHAR(450) NOT NULL PRIMARY KEY,
    state        NVARCHAR(64) NOT NULL,
    doc          NVARCHAR(MAX) NOT NULL,
    created_at   DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at   DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tc_instr_state' AND object_id = OBJECT_ID(N'treasury_clearing_instructions'))
    CREATE INDEX idx_tc_instr_state ON treasury_clearing_instructions(state);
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


class InstructionBackendUnavailable(RuntimeError):
    """Raised when a durable instruction backend is required but unavailable (fail closed)."""


class InMemoryInstructionStore:
    """Single-process instruction store — the orchestrator's original behaviour.

    ``lock()`` yields the live instruction object under a re-entrant lock, so
    mutations made inside the ``with`` block are visible without an explicit save.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._instructions: "Dict[str, ClearingInstruction]" = {}

    def add(self, instruction: "ClearingInstruction") -> None:
        with self._lock:
            self._instructions[instruction.clearing_id] = instruction

    def get(self, clearing_id: str) -> "Optional[ClearingInstruction]":
        with self._lock:
            return self._instructions.get(clearing_id)

    def save(self, instruction: "ClearingInstruction") -> None:
        # Mutations are in-place on the live object; keep the mapping authoritative.
        with self._lock:
            self._instructions[instruction.clearing_id] = instruction

    def list(
        self, state: "Optional[ClearingState]" = None
    ) -> "List[ClearingInstruction]":
        with self._lock:
            items = list(self._instructions.values())
        if state is not None:
            items = [i for i in items if i.state is state]
        return items

    @contextmanager
    def lock(self, clearing_id: str) -> "Iterator[Optional[ClearingInstruction]]":
        with self._lock:
            yield self._instructions.get(clearing_id)

    def close(self) -> None:  # symmetry with the SQL store
        pass


class SqlInstructionStore:
    """Azure SQL-backed, multi-replica-safe instruction store.

    Serialises per-instruction read-modify-write with ``UPDLOCK, HOLDLOCK``
    row locks held for the duration of the caller's transaction.
    """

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
            raise InstructionBackendUnavailable("no SQL connection string configured")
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
    def _hydrate(doc: dict) -> "ClearingInstruction":
        from .clearing import ClearingInstruction

        return ClearingInstruction.from_dict(doc)

    @staticmethod
    def _doc(raw) -> dict:
        return raw if isinstance(raw, dict) else json.loads(raw)

    def add(self, instruction: "ClearingInstruction") -> None:
        doc = instruction.to_dict()
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO treasury_clearing_instructions (clearing_id, state, doc)
                    SELECT ?, ?, ?
                    WHERE NOT EXISTS (
                        SELECT 1 FROM treasury_clearing_instructions WITH (UPDLOCK, HOLDLOCK)
                        WHERE clearing_id = ?
                    )
                    """,
                    (
                        instruction.clearing_id,
                        instruction.state.value,
                        json.dumps(doc),
                        instruction.clearing_id,
                    ),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._put_conn(conn)

    def get(self, clearing_id: str) -> "Optional[ClearingInstruction]":
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT doc FROM treasury_clearing_instructions WHERE clearing_id=?",
                    (clearing_id,),
                )
                row = cur.fetchone()
        finally:
            self._put_conn(conn)
        if row is None:
            return None
        return self._hydrate(self._doc(row[0]))

    def save(self, instruction: "ClearingInstruction") -> None:
        doc = instruction.to_dict()
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE treasury_clearing_instructions
                    SET state=?, doc=?, updated_at=SYSUTCDATETIME()
                    WHERE clearing_id=?
                    """,
                    (instruction.state.value, json.dumps(doc), instruction.clearing_id),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._put_conn(conn)

    def list(
        self, state: "Optional[ClearingState]" = None
    ) -> "List[ClearingInstruction]":
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                if state is not None:
                    cur.execute(
                        "SELECT doc FROM treasury_clearing_instructions WHERE state=? ORDER BY created_at ASC",
                        (state.value,),
                    )
                else:
                    cur.execute(
                        "SELECT doc FROM treasury_clearing_instructions ORDER BY created_at ASC"
                    )
                rows = cur.fetchall()
        finally:
            self._put_conn(conn)
        return [self._hydrate(self._doc(raw)) for (raw,) in rows]

    @contextmanager
    def lock(self, clearing_id: str) -> "Iterator[Optional[ClearingInstruction]]":
        """Row-locked read-modify-write.

        Loads the instruction under ``UPDLOCK, HOLDLOCK`` and, on clean exit,
        persists whatever mutations the caller made to the yielded object, then
        commits (releasing the lock). On exception the transaction is rolled back.
        """
        conn = self._get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT doc FROM treasury_clearing_instructions WITH (UPDLOCK, HOLDLOCK) WHERE clearing_id=?",
                    (clearing_id,),
                )
                row = cur.fetchone()
                instruction = None
                if row is not None:
                    instruction = self._hydrate(self._doc(row[0]))
                yield instruction
                if instruction is not None:
                    cur.execute(
                        """
                        UPDATE treasury_clearing_instructions
                        SET state=?, doc=?, updated_at=SYSUTCDATETIME()
                        WHERE clearing_id=?
                        """,
                        (
                            instruction.state.value,
                            json.dumps(instruction.to_dict()),
                            clearing_id,
                        ),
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


def build_instruction_store():
    """Return the appropriate instruction store for the environment.

    * Azure SQL when a connection string is configured AND pyodbc is available;
    * in-memory :class:`InMemoryInstructionStore` otherwise (dev / test / single-replica).

    In production the in-memory fallback is refused unless ``KORENET_DEV_VOLATILE=1``
    (fail closed — mirrors the ledger store contract).
    """
    override = (
        os.environ.get("KORENET_TREASURY_INSTRUCTION_BACKEND", "").strip().lower()
    )
    conn = _sql_connection_string()

    if override == "memory":
        return InMemoryInstructionStore()
    if override in ("postgres", "postgresql"):
        raise InstructionBackendUnavailable(
            "PostgreSQL treasury backends are retired; use sqlserver"
        )
    if override in ("mssql", "sql", "sqlserver") or (conn and _pyodbc_available()):
        try:
            return SqlInstructionStore(conn)
        except Exception as exc:  # fail closed in production
            logger.error("SQL instruction store init failed: %s", exc)
            if _is_production() and not _volatile_allowed():
                raise InstructionBackendUnavailable(
                    f"SQL instruction store required in production but unavailable: {exc}"
                ) from exc
            logger.warning(
                "falling back to in-memory instruction store (non-production)"
            )
            return InMemoryInstructionStore()

    if _is_production() and not _volatile_allowed():
        raise InstructionBackendUnavailable(
            "durable SQL instruction store required in production "
            "(set KORENET_SQL_CONNECTION_STRING) or KORENET_DEV_VOLATILE=1 for dev"
        )
    return InMemoryInstructionStore()
