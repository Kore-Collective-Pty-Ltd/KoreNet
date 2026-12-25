"""Bounded asynchronous SQL Server connections for Omega report repositories."""

from __future__ import annotations

import asyncio
import re
from datetime import datetime
from uuid import UUID

import pyodbc


def bind_parameters(sql, arguments):
    order = []
    output = []
    quoted = False
    index = 0
    while index < len(sql):
        character = sql[index]
        if character == "'":
            output.append(character)
            if quoted and index + 1 < len(sql) and sql[index + 1] == "'":
                output.append("'")
                index += 2
                continue
            quoted = not quoted
        elif not quoted and character == "@":
            match = re.match(r"@p([1-9][0-9]*)(?![A-Za-z0-9_])", sql[index:])
            if match:
                position = int(match.group(1)) - 1
                if position >= len(arguments):
                    raise ValueError("SQL parameter has no matching argument")
                order.append(position)
                output.append("?")
                index += len(match.group(0))
                continue
        else:
            output.append(character)
        index += 1
    if quoted or set(order) != set(range(len(arguments))):
        raise ValueError("SQL parameter arguments are incomplete or unused")
    values = tuple(
        (
            str(arguments[position])
            if isinstance(arguments[position], UUID)
            else (
                arguments[position].isoformat()
                if isinstance(arguments[position], datetime)
                else arguments[position]
            )
        )
        for position in order
    )
    return "".join(output), values


class SqlConnection:
    def __init__(self, connection):
        self.connection = connection
        self.lock = asyncio.Lock()

    async def _run(self, sql, arguments, mode):
        query, parameters = bind_parameters(sql, arguments)

        def execute():
            self.connection.timeout = 30
            cursor = self.connection.cursor()
            try:
                cursor.execute(query, parameters)
                while cursor.description is None and cursor.nextset():
                    pass
                if mode == "execute":
                    result = cursor.rowcount
                elif cursor.description is None:
                    raise ValueError("SQL query did not return a result set")
                elif mode == "scalar":
                    row = cursor.fetchone()
                    result = row[0] if row is not None else None
                else:
                    names = [column[0] for column in cursor.description]
                    result = [dict(zip(names, row)) for row in cursor.fetchall()]
                self.connection.commit()
                return result
            except BaseException:
                self.connection.rollback()
                raise
            finally:
                cursor.close()

        async with self.lock:
            return await asyncio.to_thread(execute)

    async def execute(self, sql, *arguments):
        return await self._run(sql, arguments, "execute")

    async def fetch(self, sql, *arguments):
        return await self._run(sql, arguments, "rows")

    async def fetchval(self, sql, *arguments):
        return await self._run(sql, arguments, "scalar")


class Acquisition:
    def __init__(self, pool):
        self.pool = pool
        self.connection = None

    async def __aenter__(self):
        await self.pool.capacity.acquire()
        try:
            if self.pool.closed:
                raise RuntimeError("SQL Server pool is closed")
            self.connection = await asyncio.to_thread(
                pyodbc.connect, self.pool.dsn, timeout=10, autocommit=False
            )
            return SqlConnection(self.connection)
        except BaseException:
            self.pool.capacity.release()
            raise

    async def __aexit__(self, exception_type, exception, traceback):
        try:
            if self.connection is not None:
                await asyncio.to_thread(self.connection.close)
        finally:
            self.pool.capacity.release()


class SqlPool:
    def __init__(self, dsn, maximum):
        if not dsn or maximum < 1:
            raise ValueError("SQL Server connection configuration is required")
        self.dsn = dsn
        self.maximum = maximum
        self.capacity = asyncio.Semaphore(maximum)
        self.closed = False

    def acquire(self):
        return Acquisition(self)

    async def close(self):
        self.closed = True
        for _ in range(self.maximum):
            await self.capacity.acquire()
        for _ in range(self.maximum):
            self.capacity.release()


async def create_pool(*, dsn, min_size=1, max_size=8):
    if min_size < 0 or max_size < max(1, min_size):
        raise ValueError("Invalid SQL Server connection capacity")
    pool = SqlPool(dsn, max_size)
    try:
        async with pool.acquire() as connection:
            await connection.fetchval("SELECT 1")
        return pool
    except BaseException:
        await pool.close()
        raise
