"""SQL Server connection adapter for the CRM coroutine boundary."""

from __future__ import annotations

import asyncio
import json
import os
import re
import struct
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any

import pyodbc


def _datetimeoffset(value: bytes) -> datetime:
    year, month, day, hour, minute, second, fraction, offset_hour, offset_minute = (
        struct.unpack("<6hI2h", value)
    )
    if fraction % 1000:
        raise ValueError("datetimeoffset precision exceeds Python microseconds")
    return datetime(
        year,
        month,
        day,
        hour,
        minute,
        second,
        fraction // 1000,
        tzinfo=timezone(timedelta(hours=offset_hour, minutes=offset_minute)),
    )


async def _finish_worker(worker):
    while not worker.done():
        try:
            await asyncio.shield(worker)
        except asyncio.CancelledError:
            continue
    return worker.result()


async def _offload(operation, *args, **kwargs):
    worker = asyncio.create_task(asyncio.to_thread(operation, *args, **kwargs))
    try:
        return await asyncio.shield(worker)
    except asyncio.CancelledError:
        try:
            await _finish_worker(worker)
        finally:
            raise


def connection_string(*, env_name: str = "KORENET_CRM_SQL_CONNECTION_STRING") -> str:
    raw = os.environ.get(env_name, "").strip()
    if not raw:
        raise RuntimeError(f"{env_name} is required")
    if raw.lower().startswith(("postgres://", "postgresql://")):
        raise ValueError("A SQL Server ODBC connection string is required")
    return raw


def _bind_parameter(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    # pyodbc drops tzinfo when binding, which would store the local clock time;
    # bind the same instant as naive UTC instead (D2: datetime2 columns are UTC).
    if isinstance(value, datetime) and value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def compile_query(
    query: str, parameters: tuple[Any, ...]
) -> tuple[str, tuple[Any, ...]]:
    """Bind already-authored T-SQL; never translate a SQL dialect at runtime."""
    if re.search(r"\$\d+|::|\bON\s+CONFLICT\b|\bILIKE\b|\bLIMIT\s+\d+", query, re.I):
        raise ValueError("PostgreSQL SQL is not accepted by the SQL Server adapter")
    return query, tuple(_bind_parameter(value) for value in parameters)


def _utc_row(row: dict) -> dict:
    return {
        key: (
            value.replace(tzinfo=timezone.utc)
            if isinstance(value, datetime) and value.tzinfo is None
            else value
        )
        for key, value in row.items()
    }


def bind_values(values, order, arrays=()):
    prepared = tuple(
        json.dumps(value) if index in arrays and value is not None else value
        for index, value in enumerate(values)
    )
    return tuple(prepared[index] for index in order)


class Connection:
    def __init__(
        self, raw: Any, allowed_queries=None, naive_datetime_utc: bool = False
    ):
        self.raw = raw
        self.raw.add_output_converter(-155, _datetimeoffset)
        self.allowed_queries = allowed_queries
        self.naive_datetime_utc = naive_datetime_utc
        self._in_transaction = False
        self._lock = asyncio.Lock()

    async def _query(self, query: str, parameters: tuple[Any, ...], mode: str):
        if self.allowed_queries is not None and query not in self.allowed_queries:
            raise ValueError("Query is outside the SQL Server read-only contract")
        sql, values = compile_query(query, parameters)

        def execute():
            cursor = self.raw.cursor()
            try:
                cursor.execute(sql, values)
                if mode == "execute":
                    affected = cursor.rowcount
                    for result_index in range(64):
                        if cursor.description is not None:
                            cursor.fetchall()
                        if not cursor.nextset():
                            break
                        if affected < 0 and cursor.rowcount >= 0:
                            affected = cursor.rowcount
                    else:
                        raise RuntimeError("SQL Server result-set drain limit exceeded")
                    verb = sql.split()[0].upper()
                    if affected < 0 and verb in {"INSERT", "UPDATE", "DELETE", "MERGE"}:
                        raise RuntimeError(
                            "SQL Server did not report an affected rowcount"
                        )
                    result = f"{verb} {max(affected, 0)}"
                else:
                    for result_index in range(64):
                        if cursor.description is not None or not cursor.nextset():
                            break
                    else:
                        raise RuntimeError("SQL Server result-set drain limit exceeded")
                    columns = [column[0] for column in cursor.description or ()]
                    rows = (
                        [dict(zip(columns, row)) for row in cursor.fetchall()]
                        if columns
                        else []
                    )
                    if self.naive_datetime_utc:
                        rows = [_utc_row(row) for row in rows]
                    result = rows if mode == "fetch" else (rows[0] if rows else None)
                    for result_index in range(64):
                        if not cursor.nextset():
                            break
                        if cursor.description is not None:
                            cursor.fetchall()
                    else:
                        raise RuntimeError("SQL Server result-set drain limit exceeded")
                if not self._in_transaction:
                    self.raw.commit()
                return result
            except BaseException:
                if not self._in_transaction:
                    self.raw.rollback()
                raise
            finally:
                cursor.close()

        async with self._lock:
            return await _offload(execute)

    async def execute(self, query: str, *parameters):
        return await self._query(query, parameters, "execute")

    async def fetch(self, query: str, *parameters):
        return await self._query(query, parameters, "fetch")

    async def fetchrow(self, query: str, *parameters):
        return await self._query(query, parameters, "fetchrow")

    async def fetchval(self, query: str, *parameters):
        row = await self.fetchrow(query, *parameters)
        return next(iter(row.values())) if row else None

    @asynccontextmanager
    async def transaction(self):
        if self._in_transaction:
            raise RuntimeError("Nested SQL Server transactions are not supported")
        self._in_transaction = True
        try:
            yield self
            await _offload(self.raw.commit)
        except BaseException:
            await _offload(self.raw.rollback)
            raise
        finally:
            self._in_transaction = False


_ENTRA_TOKEN: dict[str, Any] = {"token": None, "expires_on": 0.0}
_ENTRA_LOCK = threading.Lock()


def _entra_token_attrs() -> dict[int, bytes]:
    """SQL_COPT_SS_ACCESS_TOKEN attrs; token cached until 5 min before expiry."""
    with _ENTRA_LOCK:
        if (
            _ENTRA_TOKEN["token"] is None
            or time.time() > _ENTRA_TOKEN["expires_on"] - 300
        ):
            from azure.identity import DefaultAzureCredential

            access = DefaultAzureCredential(
                exclude_interactive_browser_credential=True
            ).get_token("https://database.windows.net/.default")
            _ENTRA_TOKEN["token"] = access.token
            _ENTRA_TOKEN["expires_on"] = access.expires_on
        token = _ENTRA_TOKEN["token"]
    exptoken = b"".join(bytes([b, 0]) for b in token.encode())
    return {1256: struct.pack(f"<i{len(exptoken)}s", len(exptoken), exptoken)}


class Pool:
    def __init__(
        self,
        dsn: str,
        max_size: int = 10,
        allowed_queries=None,
        naive_datetime_utc: bool = False,
    ):
        if type(max_size) is not int or max_size < 1:
            raise ValueError("SQL Server pool max_size must be a positive integer")
        self.dsn = dsn
        self.allowed_queries = allowed_queries
        # Main CRM pool only: every CRM timestamp is TIMESTAMPTZ in the source, so
        # naive datetime2 values are UTC instants (owner decision D2).
        self.naive_datetime_utc = naive_datetime_utc
        self._closed = False
        self._slots = asyncio.Semaphore(max_size)
        self._idle: list[tuple[Any, float]] = []
        self._idle_validate_after_seconds = 30.0
        # Azure SQL without an explicit auth mode or password -> Entra token auth
        # (Workload Identity in-cluster, az login locally). Never a password path.
        low = dsn.lower()
        self._entra = "database.windows.net" in low and not re.search(
            r"(?:^|;)\s*(authentication|pwd|password|trusted_connection)\s*=", low
        )

    def _connect(self):
        kwargs: dict[str, Any] = {"autocommit": False, "timeout": 10}
        if self._entra:
            kwargs["attrs_before"] = _entra_token_attrs()
        return pyodbc.connect(self.dsn, **kwargs)

    async def _open(self):
        opening = asyncio.create_task(asyncio.to_thread(self._connect))
        try:
            return await asyncio.shield(opening)
        except asyncio.CancelledError:
            raw = await _finish_worker(opening)
            await _offload(raw.close)
            raise

    async def _close_raw(self, raw):
        await _offload(raw.close)

    async def _validate(self, raw) -> bool:
        def probe():
            cursor = raw.cursor()
            try:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            finally:
                cursor.close()

        try:
            await _offload(probe)
            return True
        except Exception:
            try:
                await self._close_raw(raw)
            finally:
                return False

    async def _checkout(self):
        while self._idle:
            raw, returned_at = self._idle.pop()
            if time.monotonic() - returned_at < self._idle_validate_after_seconds:
                return raw
            if await self._validate(raw):
                return raw
        return await self._open()

    @asynccontextmanager
    async def acquire(self):
        if self._closed:
            raise RuntimeError("SQL Server pool is closed")
        await self._slots.acquire()
        try:
            if self._closed:
                raise RuntimeError("SQL Server pool is closed")
            raw = await self._checkout()
            try:
                raw.timeout = 30
                yield Connection(raw, self.allowed_queries, self.naive_datetime_utc)
            except BaseException:
                await self._close_raw(raw)
                raise
            if self._closed:
                await self._close_raw(raw)
            else:
                self._idle.append((raw, time.monotonic()))
        finally:
            self._slots.release()

    async def close(self):
        self._closed = True
        idle, self._idle = self._idle, []
        for raw, _returned_at in idle:
            await self._close_raw(raw)
