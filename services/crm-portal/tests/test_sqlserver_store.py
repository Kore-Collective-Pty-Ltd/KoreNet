import asyncio
import struct
import sys
import threading
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlserver_store
from sqlserver_store import Connection, compile_query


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


def test_pool_reuses_connection_after_successful_checkout(monkeypatch):
    raw = Mock()
    cursor = raw.cursor.return_value
    cursor.rowcount = 1
    cursor.description = None
    cursor.nextset.return_value = False
    opens = []
    monkeypatch.setattr(
        sqlserver_store.pyodbc,
        "connect",
        lambda *args, **kwargs: opens.append(args) or raw,
    )

    async def exercise():
        pool = sqlserver_store.Pool("test-only")
        for _ in range(2):
            async with pool.acquire() as connection:
                await connection.fetch("SELECT 1")
        assert len(opens) == 1
        raw.close.assert_not_called()
        await pool.close()

    asyncio.run(exercise())
    assert len(opens) == 1
    raw.close.assert_called_once()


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


class _FakeCredential:
    calls = []
    issued = []

    def __init__(self, **kwargs):
        self.kwargs = kwargs

    def get_token(self, scope):
        _FakeCredential.calls.append((scope, self.kwargs))
        token = f"token-{len(_FakeCredential.calls)}"
        return type(
            "Access", (), {"token": token, "expires_on": _FakeCredential.issued.pop(0)}
        )()


@pytest.fixture
def entra(monkeypatch):
    _FakeCredential.calls = []
    _FakeCredential.issued = []
    identity = type(sys)("azure.identity")
    identity.DefaultAzureCredential = _FakeCredential
    monkeypatch.setitem(sys.modules, "azure.identity", identity)
    monkeypatch.setitem(sqlserver_store._ENTRA_TOKEN, "token", None)
    monkeypatch.setitem(sqlserver_store._ENTRA_TOKEN, "expires_on", 0.0)
    return _FakeCredential


@pytest.mark.parametrize(
    "dsn, expected",
    [
        (
            "Driver={ODBC Driver 18 for SQL Server};Server=tcp:x.database.windows.net,1433;Database=d;Encrypt=yes;",
            True,
        ),
        (
            "Driver={ODBC Driver 18 for SQL Server};Server=tcp:x.database.windows.net;Database=d;PWD=p;",
            False,
        ),
        (
            "Driver={ODBC Driver 18 for SQL Server};Server=tcp:x.database.windows.net;Database=d; Authentication=ActiveDirectoryMsi;",
            False,
        ),
        (
            "Driver={ODBC Driver 18 for SQL Server};Server=(localdb)\\MSSQLLocalDB;Trusted_Connection=yes;",
            False,
        ),
    ],
)
def test_entra_token_auth_only_for_azure_sql_without_explicit_credentials(
    dsn, expected
):
    assert sqlserver_store.Pool(dsn)._entra is expected


def test_entra_connect_passes_length_prefixed_utf16_access_token(monkeypatch, entra):
    entra.issued = [10_000.0]
    monkeypatch.setattr(sqlserver_store.time, "time", lambda: 1_000.0)
    seen = {}
    monkeypatch.setattr(
        sqlserver_store.pyodbc,
        "connect",
        lambda dsn, **kwargs: seen.update(kwargs) or Mock(),
    )
    sqlserver_store.Pool("Server=tcp:x.database.windows.net;Database=d;")._connect()
    blob = seen["attrs_before"][1256]
    assert struct.unpack("<i", blob[:4])[0] == len(blob) - 4
    assert blob[4:].decode("utf-16-le") == "token-1"
    assert entra.calls == [
        (
            "https://database.windows.net/.default",
            {"exclude_interactive_browser_credential": True},
        )
    ]
    assert seen["autocommit"] is False


def test_entra_token_is_cached_until_five_minutes_before_expiry(monkeypatch, entra):
    entra.issued = [2_000.0, 9_000.0]
    now = {"value": 1_000.0}
    monkeypatch.setattr(sqlserver_store.time, "time", lambda: now["value"])
    first = sqlserver_store._entra_token_attrs()
    now["value"] = 1_700.0
    assert sqlserver_store._entra_token_attrs() == first
    assert len(entra.calls) == 1
    now["value"] = 1_701.0
    refreshed = sqlserver_store._entra_token_attrs()[1256][4:].decode("utf-16-le")
    assert refreshed == "token-2" and len(entra.calls) == 2


def test_entra_credential_failure_fails_closed_without_connecting(monkeypatch, entra):
    def unavailable(self, scope):
        raise RuntimeError("no workload identity")

    monkeypatch.setattr(entra, "get_token", unavailable)
    opened = []
    monkeypatch.setattr(
        sqlserver_store.pyodbc, "connect", lambda *args, **kwargs: opened.append(args)
    )
    with pytest.raises(RuntimeError, match="no workload identity"):
        sqlserver_store.Pool("Server=tcp:x.database.windows.net;Database=d;")._connect()
    assert opened == [] and sqlserver_store._ENTRA_TOKEN["token"] is None


def test_aware_datetime_parameters_bind_the_same_instant_as_naive_utc():
    from datetime import date

    local = datetime(2026, 10, 12, 6, 0, 0, 123456, tzinfo=timezone(timedelta(hours=2)))
    naive = datetime(2026, 10, 12, 4, 0, 0, 123456)
    _, values = compile_query("SELECT ?, ?, ?", (local, naive, date(2026, 10, 12)))
    assert values == (
        datetime(2026, 10, 12, 4, 0, 0, 123456),
        naive,
        date(2026, 10, 12),
    )


@pytest.mark.parametrize("utc_pool, expected_tz", [(True, timezone.utc), (False, None)])
def test_naive_result_timestamps_are_utc_only_for_the_main_pool(utc_pool, expected_tz):
    from datetime import date

    offset = datetime(2026, 10, 12, 6, 0, tzinfo=timezone(timedelta(hours=2)))
    raw = Mock()
    cursor = raw.cursor.return_value
    cursor.description = [("updated_at",), ("value_date",), ("anchored_at",), ("note",)]
    cursor.fetchall.return_value = [
        (datetime(2026, 10, 12, 4, 0, 0, 7), date(2026, 10, 12), offset, "x")
    ]
    cursor.nextset.return_value = False
    row = asyncio.run(Connection(raw, naive_datetime_utc=utc_pool).fetchrow("SELECT 1"))
    assert row["updated_at"].tzinfo is expected_tz
    assert row["updated_at"].replace(tzinfo=None) == datetime(2026, 10, 12, 4, 0, 0, 7)
    assert row["value_date"] == date(2026, 10, 12) and type(row["value_date"]) is date
    assert row["anchored_at"] == offset and row["anchored_at"].utcoffset() == timedelta(
        hours=2
    )
    assert row["note"] == "x"


def test_pool_passes_utc_mode_to_connections(monkeypatch):
    raw = Mock()
    monkeypatch.setattr(sqlserver_store.pyodbc, "connect", lambda *args, **kwargs: raw)

    async def exercise():
        pool = sqlserver_store.Pool("test-only", naive_datetime_utc=True)
        async with pool.acquire() as connection:
            return connection.naive_datetime_utc

    assert asyncio.run(exercise()) is True
    assert sqlserver_store.Pool("test-only").naive_datetime_utc is False


def _schema_rows(type_name, scale, decimal_type="decimal"):
    from main_schema import CONTRACT, physical_table

    rows = []
    for table, columns in CONTRACT.items():
        for column, spec in columns.items():
            base = spec["sqlType"].split("(")[0].lower()
            name = {
                "datetimeoffset": type_name,
                "numeric": decimal_type,
                "integer": "int",
            }.get(base, base)
            precision, scale_value = (0, scale if base == "datetimeoffset" else 0)
            if base in {"numeric", "decimal"}:
                precision, scale_value = map(
                    int, spec["sqlType"].split("(")[1].rstrip(")").split(",")
                )
            rows.append(
                {
                    "schema_name": "crm",
                    "table_name": physical_table(table),
                    "column_name": column,
                    "type_name": name,
                    "precision": precision,
                    "scale": scale_value,
                }
            )
    return rows


class _SchemaConnection:
    def __init__(self, rows):
        self.rows = rows

    async def fetchval(self, query):
        return "crm-main-sqlserver-v1"

    async def fetch(self, query):
        return self.rows


class _SchemaPool:
    def __init__(self, rows):
        self.rows = rows

    def acquire(self):
        from contextlib import asynccontextmanager

        @asynccontextmanager
        async def acquire():
            yield _SchemaConnection(self.rows)

        return acquire()


@pytest.mark.parametrize(
    "type_name, scale", [("datetimeoffset", 6), ("datetime2", 6), ("datetime2", 7)]
)
def test_main_schema_accepts_reviewed_timestamp_storage(type_name, scale):
    from main_schema import require_main_schema

    asyncio.run(
        require_main_schema(
            _SchemaPool(_schema_rows(type_name, scale, decimal_type="numeric"))
        )
    )


@pytest.mark.parametrize(
    "type_name, scale, message",
    [("datetime2", 3, "scale below 6"), ("datetime", 3, "type mismatch")],
)
def test_main_schema_rejects_lossy_or_unreviewed_timestamp_storage(
    type_name, scale, message
):
    from main_schema import require_main_schema

    with pytest.raises(RuntimeError, match=message):
        asyncio.run(require_main_schema(_SchemaPool(_schema_rows(type_name, scale))))
