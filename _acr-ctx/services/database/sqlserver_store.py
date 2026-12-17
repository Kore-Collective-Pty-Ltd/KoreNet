"""Explicit SQL Server contracts for the database service; no SQL translation."""

import asyncio
import os
import struct
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from decimal import Decimal, InvalidOperation
from datetime import datetime
from functools import partial


INSERT_TRANSACTION = (
    "INSERT INTO dbo.transactions "
    "(id, amount, currency, sender_id, receiver_id, status, created_at) "
    "VALUES (?, ?, ?, ?, ?, ?, ?)"
)
GET_TRANSACTION = "SELECT * FROM dbo.transactions WHERE id = ?"
UPDATE_TRANSACTION = (
    "UPDATE dbo.transactions SET status = ?, updated_at = ? WHERE id = ?"
)
UPDATE_SETTLEMENT = (
    "UPDATE dbo.settlements SET status = ?, updated_at = ? WHERE id = ?"
)
INSERT_FABRIC_TRANSACTION = (
    "INSERT INTO korenet.transactions "
    "(id, amount, currency, sender_id, receiver_id, status, transaction_type, "
    "reference, description, metadata) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
INSERT_FALLBACK_TRANSACTION = (
    "INSERT INTO korenet.transactions "
    "(id, amount, currency, sender_id, receiver_id, status, transaction_type, "
    "reference, description) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
AUTONOMY_STATE = (
    "SELECT state FROM kore_control.autonomy_latch WITH (HOLDLOCK) WHERE id = 1"
)
HEALTH = "SELECT 1 AS healthy"
SUPPORTED_SQL = frozenset({
    INSERT_TRANSACTION, GET_TRANSACTION, UPDATE_TRANSACTION, UPDATE_SETTLEMENT,
    INSERT_FABRIC_TRANSACTION, INSERT_FALLBACK_TRANSACTION, AUTONOMY_STATE, HEALTH,
})


def exact_amount(value):
    if isinstance(value, (float, bool)):
        raise ValueError("Amount must be an exact decimal, not float or bool")
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Amount must be an exact decimal") from None
    if not amount.is_finite():
        raise ValueError("Amount must be finite")
    return amount


def decode_datetimeoffset(value):
    year, month, day, hour, minute, second, fraction, offset_hour, offset_minute = struct.unpack(
        "<6hI2h", value
    )
    sign = "-" if offset_hour < 0 or offset_minute < 0 else "+"
    return (
        f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}."
        f"{fraction:09d}{sign}{abs(offset_hour):02d}:{abs(offset_minute):02d}"
    )


class SqlServerConnection:
    def __init__(self, dsn, connector):
        self._dsn = dsn
        self._connector = connector
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._connection = None
        self._in_transaction = False
        self._lock = asyncio.Lock()

    async def _run(self, function, *args):
        future = asyncio.get_running_loop().run_in_executor(
            self._executor, partial(function, *args)
        )
        try:
            return await asyncio.shield(future)
        except asyncio.CancelledError:
            try:
                await asyncio.shield(future)
            finally:
                raise

    def _open(self):
        self._connection = self._connector(
            self._dsn, timeout=30, autocommit=False
        )
        self._connection.timeout = 30
        self._connection.add_output_converter(-155, decode_datetimeoffset)
        cursor = self._connection.cursor()
        try:
            cursor.execute("SET NUMERIC_ROUNDABORT ON; SET ANSI_WARNINGS ON; SET XACT_ABORT ON")
            self._connection.commit()
        finally:
            cursor.close()

    async def open(self):
        await self._run(self._open)

    def _query(self, sql, parameters, fetch):
        cursor = self._connection.cursor()
        try:
            bound = tuple(
                value.isoformat() if isinstance(value, datetime) else value
                for value in parameters
            )
            cursor.execute(sql, *bound)
            if fetch:
                row = cursor.fetchone()
                result = None if row is None else dict(
                    zip((column[0] for column in cursor.description), row)
                )
            else:
                result = f"{sql.split()[0]} {cursor.rowcount}"
            if not self._in_transaction:
                self._connection.commit()
            return result
        except BaseException:
            self._connection.rollback()
            raise
        finally:
            cursor.close()

    async def _execute(self, sql, parameters, fetch):
        if sql not in SUPPORTED_SQL:
            raise ValueError("Unsupported SQL: an explicit supported T-SQL contract is required")
        if len(parameters) != sql.count("?"):
            raise ValueError("Parameter count does not match the T-SQL contract")
        if sql == AUTONOMY_STATE and not self._in_transaction:
            raise RuntimeError("Autonomy state must be read inside a transaction")
        async with self._lock:
            return await self._run(self._query, sql, parameters, fetch)

    async def execute(self, sql, *parameters):
        return await self._execute(sql, parameters, False)

    async def fetchrow(self, sql, *parameters):
        return await self._execute(sql, parameters, True)

    @asynccontextmanager
    async def transaction(self):
        if self._in_transaction:
            raise RuntimeError("Nested transactions are not supported")
        self._in_transaction = True
        try:
            yield self
            await self._run(self._connection.commit)
        except BaseException:
            await self._run(self._connection.rollback)
            raise
        finally:
            self._in_transaction = False

    async def close(self):
        try:
            if self._connection is not None:
                await self._run(self._connection.close)
        finally:
            self._executor.shutdown(wait=True)


class SqlServerPool:
    def __init__(self, dsn, connector=None):
        if not dsn or not dsn.strip():
            raise ValueError("KORENET_SQL_CONNECTION_STRING is required; no PostgreSQL fallback")
        if connector is None:
            import pyodbc
            connector = pyodbc.connect
        self._dsn = dsn
        self._connector = connector
        self._slots = asyncio.Semaphore(20)

    @classmethod
    def from_environment(cls):
        return cls(os.environ.get("KORENET_SQL_CONNECTION_STRING", ""))

    @asynccontextmanager
    async def acquire(self):
        async with self._slots:
            connection = SqlServerConnection(self._dsn, self._connector)
            try:
                await connection.open()
                yield connection
            finally:
                await connection.close()

    async def check(self):
        async with self.acquire() as connection:
            await connection.fetchrow(HEALTH)