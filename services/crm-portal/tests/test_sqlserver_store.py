import asyncio
from decimal import Decimal
import sys
import threading
import struct
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlserver_store import Connection, compile_query
import sqlserver_store


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT $1",
        "SELECT 1::int",
        "SELECT * FROM t LIMIT 1",
        "SELECT * FROM t WHERE x ILIKE 'a'",
        "INSERT INTO t VALUES (1) ON CONFLICT DO NOTHING",
    ],
)
def test_postgres_is_rejected(sql):
    with pytest.raises(ValueError, match="PostgreSQL"):
        compile_query(sql, ())


def test_static_tsql_preserves_decimal():
    amount = Decimal("123456789012345678.123456")
    assert compile_query("SELECT ? AS amount", (amount,)) == (
        "SELECT ? AS amount",
        (amount,),
    )


def test_transaction_commits_once():
    raw = Mock()
    raw.cursor.return_value.rowcount = 1
    raw.cursor.return_value.nextset.return_value = False

    async def exercise():
        connection = Connection(raw)
        async with connection.transaction():
            assert (
                await connection.execute("UPDATE t SET value=?", Decimal("1.23"))
                == "UPDATE 1"
            )
            raw.commit.assert_not_called()

    asyncio.run(exercise())
    raw.commit.assert_called_once()
    raw.rollback.assert_not_called()


def test_transaction_rolls_back_on_error():
    raw = Mock()

    async def exercise():
        async with Connection(raw).transaction():
            raise ValueError("failed")

    with pytest.raises(ValueError, match="failed"):
        asyncio.run(exercise())
    raw.rollback.assert_called_once()
    raw.commit.assert_not_called()


def test_cancellation_waits_for_odbc_before_rollback_and_close(monkeypatch):
    raw = Mock()
    cursor = raw.cursor.return_value
    cursor.rowcount = 1
    cursor.nextset.return_value = False
    entered = threading.Event()
    release = threading.Event()

    def blocked_execute(*args):
        entered.set()
        assert release.wait(5)

    cursor.execute.side_effect = blocked_execute
    monkeypatch.setattr(sqlserver_store.pyodbc, "connect", lambda *args, **kwargs: raw)

    async def exercise():
        pool = sqlserver_store.Pool("test-only")

        async def read():
            async with pool.acquire() as connection:
                async with connection.transaction():
                    await connection.execute("UPDATE t SET value=?", Decimal("1.23"))

        task = asyncio.create_task(read())
        assert await asyncio.to_thread(entered.wait, 5)
        task.cancel()
        await asyncio.sleep(0)
        raw.close.assert_not_called()
        raw.rollback.assert_not_called()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(exercise())
    raw.rollback.assert_called_once()
    raw.close.assert_called_once()
    raw.commit.assert_not_called()


def test_datetimeoffset_preserves_offset_and_microseconds():
    encoded = struct.pack("<6hI2h", 2026, 10, 11, 12, 34, 56, 123456000, -3, -30)
    assert sqlserver_store._datetimeoffset(encoded) == datetime(
        2026,
        10,
        11,
        12,
        34,
        56,
        123456,
        tzinfo=timezone(-timedelta(hours=3, minutes=30)),
    )


def test_datetimeoffset_rejects_lossy_precision():
    encoded = struct.pack("<6hI2h", 2026, 10, 11, 12, 34, 56, 123456789, 0, 0)
    with pytest.raises(ValueError, match="precision"):
        sqlserver_store._datetimeoffset(encoded)


def test_read_only_contract_rejects_write_before_cursor_access():
    raw = Mock()
    connection = Connection(raw, frozenset({"SELECT 1"}))
    with pytest.raises(ValueError, match="read-only"):
        asyncio.run(connection.execute("DELETE FROM records"))
    raw.cursor.assert_not_called()


def test_execute_drains_output_before_commit_preserving_rowcount():
    raw = Mock()
    cursor = raw.cursor.return_value
    cursor.rowcount = 3
    cursor.description = [("id",)]
    cursor.nextset.side_effect = [True, False]
    assert (
        asyncio.run(
            Connection(raw).execute(
                "MERGE records USING source ON 1=0 WHEN NOT MATCHED THEN INSERT (id) VALUES (1);"
            )
        )
        == "MERGE 3"
    )
    assert cursor.fetchall.call_count == 2
    raw.commit.assert_called_once()


def test_result_set_drain_is_bounded_and_rolls_back():
    raw = Mock()
    raw.cursor.return_value.rowcount = 1
    raw.cursor.return_value.description = None
    raw.cursor.return_value.nextset.return_value = True
    with pytest.raises(RuntimeError, match="drain limit"):
        asyncio.run(Connection(raw).execute("UPDATE records SET value=1"))
    assert raw.cursor.return_value.nextset.call_count == 64
    raw.rollback.assert_called_once()
    raw.commit.assert_not_called()


def test_queued_acquire_cannot_open_after_pool_close(monkeypatch):
    raw = Mock()
    opens = []
    monkeypatch.setattr(
        sqlserver_store.pyodbc,
        "connect",
        lambda *args, **kwargs: opens.append(args) or raw,
    )

    async def exercise():
        pool = sqlserver_store.Pool("test-only", max_size=1)
        async with pool.acquire():

            async def pending():
                async with pool.acquire():
                    raise AssertionError("Closed pool yielded a connection")

            task = asyncio.create_task(pending())
            await asyncio.sleep(0)
            await pool.close()
        with pytest.raises(RuntimeError, match="closed"):
            await task

    asyncio.run(exercise())
    assert len(opens) == 1


def test_bind_map_only_reorders_values_and_json_encodes_arrays():
    amount = Decimal("9999999999999999.99")
    assert sqlserver_store.bind_values((amount, ["A", "B"]), (1, 0, 0), (1,)) == (
        '["A", "B"]',
        amount,
        amount,
    )


@pytest.mark.parametrize("size", [0, -1, True, 1.5])
def test_invalid_pool_size_is_rejected_without_blocking(size):
    with pytest.raises(ValueError, match="positive integer"):
        sqlserver_store.Pool("test-only", max_size=size)


def test_repeated_cancellation_waits_for_active_query_before_cleanup(monkeypatch):
    raw = Mock()
    cursor = raw.cursor.return_value
    cursor.rowcount = 1
    cursor.nextset.return_value = False
    entered = threading.Event()
    release = threading.Event()

    def blocked_execute(*args):
        entered.set()
        assert release.wait(5)

    cursor.execute.side_effect = blocked_execute
    monkeypatch.setattr(sqlserver_store.pyodbc, "connect", lambda *args, **kwargs: raw)

    async def exercise():
        async def read():
            async with sqlserver_store.Pool("test-only").acquire() as connection:
                async with connection.transaction():
                    await connection.execute("UPDATE t SET value=?", Decimal("1.23"))

        task = asyncio.create_task(read())
        assert await asyncio.to_thread(entered.wait, 5)
        task.cancel()
        await asyncio.sleep(0)
        task.cancel()
        await asyncio.sleep(0)
        raw.rollback.assert_not_called()
        raw.close.assert_not_called()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(exercise())
    raw.rollback.assert_called_once()
    raw.close.assert_called_once()
    raw.commit.assert_not_called()


def test_repeated_cancellation_closes_connection_after_open_finishes(monkeypatch):
    raw = Mock()
    entered = threading.Event()
    release = threading.Event()

    def blocked_open(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return raw

    monkeypatch.setattr(sqlserver_store.pyodbc, "connect", blocked_open)

    async def exercise():
        async def read():
            async with sqlserver_store.Pool("test-only").acquire():
                raise AssertionError("Cancelled acquire yielded a connection")

        task = asyncio.create_task(read())
        assert await asyncio.to_thread(entered.wait, 5)
        task.cancel()
        await asyncio.sleep(0)
        task.cancel()
        await asyncio.sleep(0)
        raw.close.assert_not_called()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(exercise())
    raw.close.assert_called_once()
