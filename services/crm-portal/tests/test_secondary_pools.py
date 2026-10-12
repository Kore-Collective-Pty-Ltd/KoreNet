import ast
import asyncio
from contextlib import asynccontextmanager
from decimal import Decimal
import logging
import os
from pathlib import Path
import sys
import uuid

import pyodbc
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from import_preflight import (
    DEFAULT_SCHEMA_SQL,
    SECONDARY_COLUMNS,
    SECONDARY_METADATA_SQL,
    exact_payroll_amount,
    require_secondary_schema,
)
from pool_path_queries import (
    CRYPTO_OUTCOME_SQL,
    PAYROLL_CARD_RECORD_SQL,
    PAYROLL_LINKED_ACCOUNT_SQL,
)
from sqlserver_store import Connection, bind_values, connection_string
from main_pool_queries import main_query


class FakeConnection:
    def __init__(self, rows=(), failure_at=None):
        self.rows = rows
        self.failure_at = failure_at
        self.calls = []
        self.commits = 0
        self.rollbacks = 0
        self.in_transaction = False

    @asynccontextmanager
    async def transaction(self):
        self.in_transaction = True
        try:
            yield self
        except BaseException:
            self.rollbacks += 1
            raise
        else:
            self.commits += 1
        finally:
            self.in_transaction = False

    async def fetch(self, sql, *values):
        self.calls.append((sql, values))
        return self.rows

    async def execute(self, sql, *values):
        self.calls.append((sql, values))
        if self.failure_at == len(self.calls):
            raise RuntimeError("private driver connection information")
        return "UPDATE 1"


class FakePool:
    def __init__(self, connection):
        self.connection = connection
        self.closed = False

    @asynccontextmanager
    async def acquire(self):
        yield self.connection

    async def close(self):
        self.closed = True


def payroll_record(amount=Decimal("9999999999999999.99")):
    return {
        "employee_id": "fixture-employee",
        "full_name": "Test Fixture",
        "email": "fixture@example.invalid",
        "username": "fixture",
        "card_form": "VIRTUAL",
        "card_number": "0000000000001234",
        "card_expiry_mmyy": "1230",
        "amount_usd": amount,
        "activated_at": None,
        "load_ref": "fixture-load",
    }


def extracted_owner(name, factory, crm, **extra):
    tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
    owner = next(
        node
        for node in tree.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == name
    )
    owner.decorator_list = []

    async def checked(connection, owner):
        return None

    scope = {
        "List": list,
        "Dict": dict,
        "Any": object,
        "SqlServerPool": factory,
        "connection_string": connection_string,
        "bind_values": bind_values,
        "_pool": FakePool(crm),
        "main_query": main_query,
        "PAYROLL_CARD_RECORD_SQL": PAYROLL_CARD_RECORD_SQL,
        "PAYROLL_LINKED_ACCOUNT_SQL": PAYROLL_LINKED_ACCOUNT_SQL,
        "CRYPTO_OUTCOME_SQL": CRYPTO_OUTCOME_SQL,
        "DEFAULT_SCHEMA_SQL": DEFAULT_SCHEMA_SQL,
        "SECONDARY_METADATA_SQL": SECONDARY_METADATA_SQL,
        "require_secondary_schema": checked,
        "exact_payroll_amount": exact_payroll_amount,
        "_payroll_employee_email": lambda row: row["email"],
        "_fabric_card_record_id": lambda employee, form: employee + "-" + form,
        "_CRYPTO_TERMINAL_STATUSES": frozenset(
            {"CONFIRMED", "COMPLETED", "FAILED", "REJECTED"}
        ),
        "log": logging.getLogger("isolated-crm-test"),
    }
    scope.update(extra)
    exec(
        compile(
            ast.Module(body=[owner], type_ignores=[]), "isolated-crm-owner", "exec"
        ),
        scope,
    )
    return scope[name]


def test_payroll_pair_is_atomic_and_exact(monkeypatch):
    monkeypatch.setenv(
        "KORENET_CRM_FABRIC_WRITER_SQL_CONNECTION_STRING", "fixture-only"
    )
    fabric = FakeConnection()
    pool = FakePool(fabric)
    owner = extracted_owner(
        "_sync_payroll_card_loads_to_fabric",
        lambda *args, **kwargs: pool,
        FakeConnection([payroll_record()]),
    )
    result = asyncio.run(owner(["fixture-employee"], correlation_id="test-correlation"))
    assert result["synced"] == 1 and result["success"]
    assert pool.closed and fabric.commits == 1 and fabric.rollbacks == 0
    assert len(fabric.calls) == 2
    assert fabric.calls[0][0] == PAYROLL_CARD_RECORD_SQL
    assert fabric.calls[1][0] == PAYROLL_LINKED_ACCOUNT_SQL
    assert Decimal("9999999999999999.99") in fabric.calls[0][1]
    assert not any(
        isinstance(value, float) for _, values in fabric.calls for value in values
    )


def test_second_payroll_write_rolls_back_pair_and_sanitizes_error(monkeypatch):
    monkeypatch.setenv(
        "KORENET_CRM_FABRIC_WRITER_SQL_CONNECTION_STRING", "fixture-only"
    )
    fabric = FakeConnection(failure_at=2)
    pool = FakePool(fabric)
    owner = extracted_owner(
        "_sync_payroll_card_loads_to_fabric",
        lambda *args, **kwargs: pool,
        FakeConnection([payroll_record()]),
    )
    result = asyncio.run(owner(["fixture-employee"], correlation_id="test-correlation"))
    assert not result["success"] and result["synced"] == 0
    assert fabric.commits == 0 and fabric.rollbacks == 1 and pool.closed
    assert "private driver" not in str(result)


@pytest.mark.parametrize(
    "amount",
    [1.2, None, Decimal("NaN"), Decimal("1.001"), Decimal("10000000000000000")],
)
def test_invalid_payroll_amount_never_writes(monkeypatch, amount):
    monkeypatch.setenv(
        "KORENET_CRM_FABRIC_WRITER_SQL_CONNECTION_STRING", "fixture-only"
    )
    fabric = FakeConnection()
    pool = FakePool(fabric)
    owner = extracted_owner(
        "_sync_payroll_card_loads_to_fabric",
        lambda *args, **kwargs: pool,
        FakeConnection([payroll_record(amount)]),
    )
    result = asyncio.run(owner(["fixture-employee"], correlation_id="test-correlation"))
    assert not result["success"] and not fabric.calls and pool.closed


@pytest.mark.parametrize(
    "name,setting",
    [
        (
            "_sync_payroll_card_loads_to_fabric",
            "KORENET_CRM_FABRIC_WRITER_SQL_CONNECTION_STRING",
        ),
        (
            "_reconcile_crypto_transactions_from_fabric",
            "KORENET_CRM_CRYPTO_SQL_CONNECTION_STRING",
        ),
    ],
)
def test_secondary_configuration_cannot_fall_back(monkeypatch, name, setting):
    monkeypatch.delenv(setting, raising=False)
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "postgresql://unused/other")
    factory_calls = []
    owner = extracted_owner(
        name, lambda *args, **kwargs: factory_calls.append(args), FakeConnection()
    )
    with pytest.raises(RuntimeError, match=setting):
        asyncio.run(
            owner([], correlation_id="corr") if "payroll" in name else owner("corr")
        )
    assert not factory_calls


def test_crypto_pool_has_exact_select_allowlist_and_independent_dsn(monkeypatch):
    monkeypatch.setenv(
        "KORENET_CRM_CRYPTO_SQL_CONNECTION_STRING", "fixture-reader-only"
    )
    factory_calls = []
    pool = FakePool(
        FakeConnection(
            [
                {
                    "status": "CONFIRMED",
                    "block_number": 7,
                    "confirmed_at": None,
                    "tx_hash": "fixture-hash",
                    "transaction_id": "fixture-payment",
                }
            ]
        )
    )
    crm = FakeConnection()

    def factory(dsn, **kwargs):
        factory_calls.append((dsn, kwargs))
        return pool

    owner = extracted_owner("_reconcile_crypto_transactions_from_fabric", factory, crm)
    result = asyncio.run(owner("corr"))
    assert factory_calls[0][0] == "fixture-reader-only"
    assert factory_calls[0][1]["allowed_queries"] == frozenset(
        {CRYPTO_OUTCOME_SQL, DEFAULT_SCHEMA_SQL, SECONDARY_METADATA_SQL}
    )
    assert pool.connection.calls[0][0] == CRYPTO_OUTCOME_SQL
    assert pool.closed and crm.commits == 1 and result["updated"] == 1


def metadata_rows(owner):
    return [
        {
            "schema_name": "fabric" if owner == "crypto" else "dbo",
            "table_name": table,
            "column_name": column,
            "type_name": "decimal",
            "precision": 18,
            "scale": 2,
        }
        for table, columns in SECONDARY_COLUMNS[owner].items()
        for column in columns
    ]


@pytest.mark.parametrize("owner", ["crypto", "payroll"])
def test_schema_contract_preflight_is_select_only(owner):
    connection = FakeConnection(metadata_rows(owner))
    connection.fetchval = lambda query: asyncio.sleep(0, result="dbo")
    asyncio.run(require_secondary_schema(connection, owner))
    assert connection.calls == [(SECONDARY_METADATA_SQL, ())]


def test_schema_contract_rejects_float_and_missing_case_exact_table():
    for mode in ("float", "wrong-case", "too-narrow"):
        rows = metadata_rows("payroll")
        for row in rows:
            if row["column_name"] == "Balance":
                row.update(
                    type_name="float" if mode == "float" else "decimal",
                    table_name="cardrecords" if mode == "wrong-case" else "CardRecords",
                    precision=17 if mode == "too-narrow" else 18,
                )
        connection = FakeConnection(rows)
        connection.fetchval = lambda query: asyncio.sleep(0, result="dbo")
        with pytest.raises(RuntimeError):
            asyncio.run(require_secondary_schema(connection, "payroll"))


@pytest.fixture
def localdb():
    if os.environ.get("CRM_TEST_LOCALDB") != "1":
        pytest.skip("Opt-in disposable LocalDB check")
    name = "crm_port_test_" + uuid.uuid4().hex
    driver = next(
        (
            name
            for name in (
                "ODBC Driver 18 for SQL Server",
                "ODBC Driver 17 for SQL Server",
            )
            if name in pyodbc.drivers()
        ),
        None,
    )
    if driver is None:
        pytest.fail(
            "A Microsoft SQL Server ODBC driver is required for LocalDB validation"
        )
    base = (
        f"DRIVER={{{driver}}};"
        + r"SERVER=(localdb)\MSSQLLocalDB;Trusted_Connection=yes;Encrypt=no;"
    )
    admin = pyodbc.connect(base + "DATABASE=master;", autocommit=True, timeout=10)
    admin.execute(f"CREATE DATABASE [{name}] COLLATE Latin1_General_100_CS_AS")
    raw = None
    try:
        raw = pyodbc.connect(base + f"DATABASE={name};", autocommit=False, timeout=10)
        yield raw, name
    finally:
        if raw is not None:
            raw.close()
        admin.execute(
            f"ALTER DATABASE [{name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE"
        )
        admin.execute(f"DROP DATABASE [{name}]")
        admin.close()


def create_secondary_fixture(raw):
    money = {
        "Balance",
        "AvailableBalance",
        "PendingBalance",
        "available_balance",
        "pending_balance",
    }
    times = {
        "ActivatedAt",
        "CreatedAt",
        "UpdatedAt",
        "linked_at",
        "confirmed_at",
        "created_at",
    }
    bits = {
        "IsVirtual",
        "IsPrimaryFunding",
        "OnlineTransactionsEnabled",
        "InternationalTransactionsEnabled",
        "is_reconciled",
    }
    integers = {"ExpiryMonth", "ExpiryYear", "confirmations", "block_number"}
    raw.execute("CREATE SCHEMA [fabric] AUTHORIZATION [dbo]")
    for owner, tables in SECONDARY_COLUMNS.items():
        for table, columns in tables.items():
            definitions = []
            for column in columns:
                kind = (
                    "decimal(18,2)"
                    if column in money
                    else (
                        "datetimeoffset(6)"
                        if column in times
                        else (
                            "bit"
                            if column in bits
                            else "bigint" if column in integers else "nvarchar(4000)"
                        )
                    )
                )
                if column in {"Id", "id"}:
                    kind = "nvarchar(128) PRIMARY KEY"
                definitions.append(f"[{column}] {kind}")
            schema = "fabric" if owner == "crypto" else "dbo"
            raw.execute(f"CREATE TABLE [{schema}].[{table}] ({', '.join(definitions)})")
    raw.commit()


def test_localdb_secondary_tsql_precision_idempotency_and_rollback(localdb):
    raw, name = localdb
    create_secondary_fixture(raw)

    async def exercise():
        connection = Connection(raw)
        await require_secondary_schema(connection, "payroll")
        amount = Decimal("9999999999999999.99")
        card_values = (
            "fixture-id",
            "fixture-hash",
            "1234",
            "VIRTUAL",
            "Test Fixture",
            "fixture@example.invalid",
            "fixture@example.invalid",
            True,
            True,
            amount,
            amount,
            None,
            "{}",
            12,
            2030,
        )
        bank_values = (
            "fixture-linked",
            "fixture@example.invalid",
            "virtual_card",
            "Test Fixture",
            "****1234",
            amount,
            "fixture@example.invalid",
        )
        async with connection.transaction():
            assert (
                await connection.execute(PAYROLL_CARD_RECORD_SQL, *card_values)
                == "MERGE 1"
            )
            assert (
                await connection.execute(PAYROLL_LINKED_ACCOUNT_SQL, *bank_values)
                == "MERGE 1"
            )
        async with connection.transaction():
            assert (
                await connection.execute(PAYROLL_CARD_RECORD_SQL, *card_values)
                == "MERGE 1"
            )
        assert (
            await connection.fetchval(
                "SELECT Balance FROM CardRecords WHERE Id=?", "fixture-id"
            )
            == amount
        )
        assert await connection.fetchval("SELECT COUNT(*) FROM CardRecords") == 1
        with pytest.raises(ValueError, match="rollback probe"):
            async with connection.transaction():
                await connection.execute(
                    PAYROLL_CARD_RECORD_SQL, "rollback-id", *card_values[1:]
                )
                await connection.execute(
                    PAYROLL_LINKED_ACCOUNT_SQL, "rollback-linked", *bank_values[1:]
                )
                raise ValueError("rollback probe")
        assert (
            await connection.fetchval(
                "SELECT COUNT(*) FROM CardRecords WHERE Id=?", "rollback-id"
            )
            == 0
        )
        assert (
            await connection.fetchval(
                "SELECT COUNT(*) FROM linked_bank_accounts WHERE id=?",
                "rollback-linked",
            )
            == 0
        )
        await require_secondary_schema(connection, "crypto")
        await connection.execute(
            "INSERT INTO [fabric].crypto_transactions (transaction_id,status,created_at) VALUES (?, ?, SYSUTCDATETIME())",
            "fixture-payment",
            "CONFIRMED",
        )
        reader = Connection(raw, frozenset({CRYPTO_OUTCOME_SQL}))
        rows = await reader.fetch(CRYPTO_OUTCOME_SQL, '["CONFIRMED", "FAILED"]')
        assert rows[0]["transaction_id"] == "fixture-payment"
        with pytest.raises(ValueError, match="read-only"):
            await reader.execute("DELETE FROM fabric.crypto_transactions")

    asyncio.run(exercise())
