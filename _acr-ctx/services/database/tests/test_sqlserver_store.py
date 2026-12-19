import asyncio
import ast
import importlib.util
import json
import struct
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


spec = importlib.util.spec_from_file_location(
    "database_sqlserver_store", Path(__file__).parents[1] / "sqlserver_store.py"
)
store = importlib.util.module_from_spec(spec)
spec.loader.exec_module(store)


@pytest.fixture
def database():
    connection = MagicMock()
    cursor = connection.cursor.return_value
    cursor.rowcount = 0
    cursor.description = [("amount",), ("status",)]
    cursor.fetchone.return_value = (Decimal("123456789.123456789"), "pending")
    connector = MagicMock(return_value=connection)
    return store.SqlServerPool("test-only", connector), connection, cursor, connector


@pytest.mark.asyncio
async def test_parameter_binding_exact_rows_and_worker_affinity(database):
    pool, connection, cursor, connector = database
    main_thread = threading.get_ident()
    worker_threads = []
    cursor.execute.side_effect = lambda *args: worker_threads.append(threading.get_ident())
    async with pool.acquire() as sql:
        cursor.execute.reset_mock()
        worker_threads.clear()
        connection.commit.reset_mock()
        row = await sql.fetchrow(store.GET_TRANSACTION, "id'; DROP TABLE x;--")
        assert row["amount"] == Decimal("123456789.123456789")
        assert await sql.execute(store.UPDATE_TRANSACTION, "pending", None, "id") == "UPDATE 0"
    assert len(set(worker_threads)) == 1
    assert worker_threads[0] != main_thread
    assert cursor.execute.call_args_list[0].args == (
        store.GET_TRANSACTION, "id'; DROP TABLE x;--"
    )
    connector.assert_called_once_with("test-only", timeout=30, autocommit=False)
    assert connection.commit.call_count == 2
    connection.close.assert_called_once()


@pytest.mark.asyncio
async def test_transaction_commit_and_rollback(database):
    pool, connection, cursor, _ = database
    async with pool.acquire() as sql:
        connection.commit.reset_mock()
        async with sql.transaction():
            await sql.fetchrow(store.AUTONOMY_STATE)
            await sql.execute(store.UPDATE_TRANSACTION, "pending", None, "id")
            connection.commit.assert_not_called()
        connection.commit.assert_called_once()
        with pytest.raises(RuntimeError, match="refused"):
            async with sql.transaction():
                raise RuntimeError("refused")
    connection.rollback.assert_called_once()


@pytest.mark.asyncio
async def test_unknown_sql_identifiers_and_latch_without_transaction_rejected(database):
    pool, _, cursor, _ = database
    async with pool.acquire() as sql:
        cursor.execute.reset_mock()
        for sql_text in ("SELECT * FROM transactions WHERE id = $1", "DELETE FROM dbo.transactions", "SELECT * FROM evil.transactions"):
            with pytest.raises(ValueError, match="explicit supported T-SQL"):
                await sql.fetchrow(sql_text, "id")
        with pytest.raises(ValueError, match="Parameter count"):
            await sql.fetchrow(store.GET_TRANSACTION)
        with pytest.raises(RuntimeError, match="inside a transaction"):
            await sql.fetchrow(store.AUTONOMY_STATE)
    cursor.execute.assert_not_called()


@pytest.mark.asyncio
async def test_sql_failure_rolls_back_without_retry(database):
    pool, connection, cursor, _ = database
    async with pool.acquire() as sql:
        cursor.execute.reset_mock()
        connection.commit.reset_mock()
        cursor.execute.side_effect = RuntimeError("database failure")
        with pytest.raises(RuntimeError, match="database failure"):
            await sql.execute(store.UPDATE_TRANSACTION, "pending", None, "id")
    cursor.execute.assert_called_once()
    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()


def test_exact_amount_and_missing_configuration():
    assert store.exact_amount("100000000000.000000001") == Decimal("100000000000.000000001")
    for value in (1.1, True, "NaN", "Infinity", "broken"):
        with pytest.raises(ValueError):
            store.exact_amount(value)
    with pytest.raises(ValueError, match="required"):
        store.SqlServerPool("")


@pytest.mark.parametrize("offset_hour,offset_minute,suffix", [(5, 30, "+05:30"), (0, -30, "-00:30")])
def test_datetimeoffset_preserves_full_precision(offset_hour, offset_minute, suffix):
    value = struct.pack("<6hI2h", 2026, 10, 11, 12, 13, 14, 123456700, offset_hour, offset_minute)
    assert store.decode_datetimeoffset(value) == f"2026-10-11T12:13:14.123456700{suffix}"


def service_methods(filename, class_name, method_names):
    source = Path(__file__).parents[1] / filename
    tree = ast.parse(source.read_text(encoding="utf-8"))
    service_class = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name)
    selected = [node for node in service_class.body if isinstance(node, ast.AsyncFunctionDef) and node.name in method_names]
    assert len(selected) == len(method_names)
    latch = [node for node in tree.body if isinstance(node, ast.AsyncFunctionDef) and node.name == "assert_may_act"]
    harness = ast.Module(body=latch + [ast.ClassDef(name="Harness", bases=[], keywords=[], body=selected, decorator_list=[])], type_ignores=[])
    metrics = MagicMock()
    namespace = dict(vars(store))
    namespace.update(
        asyncio=asyncio, json=json, uuid=uuid, datetime=datetime, timezone=timezone,
        logger=MagicMock(), Dict=dict, List=list, Any=object,
        grpc=SimpleNamespace(StatusCode=SimpleNamespace(INTERNAL="internal", NOT_FOUND="not-found")),
        database_service_pb2=SimpleNamespace(TransactionResponse=lambda **args: SimpleNamespace(**args), StatusResponse=lambda **args: SimpleNamespace(**args)),
        OPERATION_DURATION=metrics, DATABASE_OPERATIONS=metrics, REDIS_OPERATIONS=metrics,
    )
    exec(compile(ast.fix_missing_locations(harness), str(source), "exec"), namespace)
    return namespace["Harness"]()


@pytest.mark.asyncio
async def test_anchor_create_read_update_and_exact_amount(database):
    pool, _, cursor, _ = database
    service = service_methods("database_service.py", "KoreNetDatabaseService", {"CreateTransaction", "GetTransaction", "UpdateTransactionStatus"})
    service.sql_pool = pool
    service.redis_client = MagicMock()
    service.redis_client.get.return_value = None
    service._record_fabric_transaction = AsyncMock()
    service._publish_message = MagicMock()
    service.executor = ThreadPoolExecutor(max_workers=1)
    try:
        request = SimpleNamespace(amount="100000000000.000000001", currency="USD", sender="sender", receiver="receiver")
        response = await service.CreateTransaction(request, MagicMock())
        assert response.status == "pending"
        insert = next(call for call in cursor.execute.call_args_list if call.args[0] == store.INSERT_TRANSACTION)
        assert insert.args[2] == Decimal(request.amount)
        assert insert.args[7].endswith("+00:00")
        cursor.description = [("id",), ("amount",), ("currency",), ("status",)]
        cursor.fetchone.return_value = (response.transaction_id, Decimal(request.amount), "USD", "pending")
        found = await service.GetTransaction(SimpleNamespace(transaction_id=response.transaction_id), MagicMock())
        assert found.amount == request.amount
        context = MagicMock()
        await service.UpdateTransactionStatus(SimpleNamespace(transaction_id=response.transaction_id, status="complete"), context)
        context.set_code.assert_called_once_with("not-found")
    finally:
        service.executor.shutdown()


@pytest.mark.asyncio
async def test_cancelled_transaction_drains_worker_and_rolls_back(database):
    pool, connection, cursor, _ = database
    started = threading.Event()
    release = threading.Event()
    async with pool.acquire() as sql:
        connection.commit.reset_mock()
        def blocked(*args):
            started.set()
            assert release.wait(3)
        cursor.execute.side_effect = blocked
        async def operation():
            async with sql.transaction():
                await sql.execute(store.UPDATE_TRANSACTION, "pending", None, "id")
        task = asyncio.create_task(operation())
        assert await asyncio.to_thread(started.wait, 3)
        task.cancel()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["ARMED", "DISARMED", None])
async def test_fabric_write_preserves_latch_transaction_and_exact_values(database, state):
    pool, connection, cursor, _ = database
    service = service_methods("fabric_first_database_service.py", "KoreNetFabricDatabaseService", {"_fabric_create_transaction"})
    service.sql_pool = pool
    contract = SimpleNamespace(submit_transaction=AsyncMock(return_value=SimpleNamespace(transaction_id="fabric-id")))
    service.fabric_channel_manager = SimpleNamespace(
        contracts={"transaction-channel": contract}, publish_service_event=AsyncMock()
    )
    service.redis_pool = SimpleNamespace(setex=AsyncMock())
    service.transaction_counter = MagicMock()
    service.logger = MagicMock()
    cursor.description = [("state",)]
    cursor.fetchone.return_value = None if state is None else (state,)
    payload = {"id": "tx-id", "amount": "123456789.123456789", "currency": "USD", "sender_id": "sender", "receiver_id": "receiver", "status": "pending"}
    if state == "ARMED":
        result = await service._fabric_create_transaction([json.dumps(payload)])
        assert result["fabric_tx_id"] == "fabric-id"
        insert = next(call for call in cursor.execute.call_args_list if call.args[0] == store.INSERT_FABRIC_TRANSACTION)
        assert insert.args[2] == Decimal(payload["amount"])
        assert connection.commit.call_count == 2
    else:
        with pytest.raises(RuntimeError, match="not ARMED"):
            await service._fabric_create_transaction([json.dumps(payload)])
        assert not any(call.args[0] == store.INSERT_FABRIC_TRANSACTION for call in cursor.execute.call_args_list)
        connection.rollback.assert_called_once()
        service.redis_pool.setex.assert_not_called()
    assert any(call.args[0] == store.AUTONOMY_STATE for call in cursor.execute.call_args_list)