"""Isolated SQL Server adapter checks; no database or network access."""

import ast
import importlib.util
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def wealth(monkeypatch):
    monkeypatch.setenv("BANK_DASHBOARD_SQL_CONNECTION_STRING", "isolated-test-dsn")
    logger = Mock()
    monkeypatch.setitem(sys.modules, "korenet_observability",
                        SimpleNamespace(KoreSovereignLogger=lambda name: logger))
    monkeypatch.setitem(sys.modules, "pyodbc", SimpleNamespace(connect=Mock()))
    path = Path(__file__).resolve().parents[1] / "wealth_pg.py"
    spec = importlib.util.spec_from_file_location("bank_dashboard_wealth_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def connection(wealth, database_permissions=None, object_permissions=None, failure=None):
    cursor = Mock()
    cursor.description = [("account_id",)]
    cursor.fetchall.side_effect = [
        [(permission,) for permission in (database_permissions or ["CONNECT"])],
        [(permission,) for permission in (object_permissions or ["SELECT"])],
        [("test-account",)],
    ]
    if failure:
        cursor.execute.side_effect = failure
    conn = Mock()
    conn.cursor.return_value = cursor
    wealth.pyodbc.connect.return_value = conn
    return conn, cursor


def test_read_only_transaction_and_cleanup(wealth):
    conn, cursor = connection(wealth)
    query = "SELECT account_id FROM ledger.ledger_accounts"
    assert wealth._rows(query) == [{"account_id": "test-account"}]
    wealth.pyodbc.connect.assert_called_once_with(
        "isolated-test-dsn", timeout=10, autocommit=False, attrs_before={101: 1}
    )
    assert conn.timeout == 10
    assert cursor.execute.call_args_list[0].args == (
        "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ",
    )
    cursor.execute.assert_any_call(
        "SELECT permission_name FROM sys.fn_my_permissions(?, 'OBJECT')",
        ("ledger.ledger_accounts",),
    )
    conn.rollback.assert_called_once()
    conn.commit.assert_not_called()
    conn.close.assert_called_once()
    cursor.close.assert_called_once()


@pytest.mark.parametrize("scope,permission", [
    ("database", "CONTROL"), ("database", "INSERT"),
    ("database", "CREATE TABLE"), ("object", "UPDATE"),
    ("object", "DELETE"), ("object", "ALTER"), ("object", "CONTROL"),
])
def test_writable_principal_rejected_before_data_read(wealth, scope, permission):
    conn, cursor = connection(
        wealth,
        database_permissions=["CONNECT", permission] if scope == "database" else None,
        object_permissions=["SELECT", permission] if scope == "object" else None,
    )
    query = "SELECT account_id FROM ledger.ledger_accounts"
    with pytest.raises(RuntimeError, match="Wealth SQL query failed"):
        wealth._rows(query)
    assert not any(call.args[0] == query for call in cursor.execute.call_args_list)
    conn.rollback.assert_called_once()
    conn.close.assert_called_once()
    wealth.log.error.assert_called_once()


def test_failure_sanitized_and_rolled_back(wealth):
    conn, cursor = connection(wealth, failure=RuntimeError("sensitive-dsn"))
    with pytest.raises(RuntimeError, match="^Wealth SQL query failed$"):
        wealth._rows("SELECT account_id FROM ledger.ledger_accounts")
    assert "sensitive-dsn" not in str(wealth.log.error.call_args)
    cursor.close.assert_called_once()
    conn.rollback.assert_called_once()
    conn.close.assert_called_once()


@pytest.mark.parametrize("cents,expected", [
    (None, None), (0, "0.00"), (-1, "-0.01"),
    (9223372036854775807, "92233720368547758.07"),
    (Decimal("10000000000000000000000000000000000001"),
     "100000000000000000000000000000000000.01"),
])
def test_exact_cents(wealth, cents, expected):
    assert wealth._money(cents) == expected


@pytest.mark.parametrize("value", [1.5, Decimal("1.5"), True, "100", Decimal("NaN")])
def test_invalid_cents_not_truncated(wealth, value):
    with pytest.raises(ValueError):
        wealth._money(value)


def test_exact_amount_and_unknown(wealth):
    assert wealth._amount(Decimal("123456789012345678901234567890.12345678")) == (
        "123456789012345678901234567890.12345678"
    )
    assert wealth._amount(None) is None
    with pytest.raises(ValueError):
        wealth._amount(0.1)


def test_all_readers_use_tsql(wealth):
    wealth._rows = Mock(return_value=[])
    for reader in (wealth.korenet_accounts, wealth.cards, wealth.treasury_positions,
                   wealth.recent_entries, wealth.payments,
                   wealth.unconfirmed_settlement_gaps, wealth.payments_summary):
        reader()
    wealth._rows.return_value = [{"payment_intents": 1, "liquidity_credits": 2,
                                  "market_orders": 3}]
    assert wealth.crypto_treasury_summary()["marketOrders"] == 3
    for call in wealth._rows.call_args_list:
        query = call.args[0]
        assert "LIMIT" not in query
        assert "%s" not in query
        assert "::" not in query
        assert "THEN true" not in query
    wealth._rows.return_value = []
    wealth.payments(500)
    assert wealth._rows.call_args.args[1] == (100,)
    assert "TOP (?)" in wealth._rows.call_args.args[0]
    wealth.recent_entries(-5)
    assert wealth._rows.call_args.args[1] == (1,)


def test_no_postgres_configuration_fallback(wealth, monkeypatch):
    wealth._CONN_STR = ""
    monkeypatch.setenv("POSTGRES_CONNECTION_STRING", "must-not-be-used")
    assert not wealth.available()
    with pytest.raises(RuntimeError, match="not configured"):
        wealth._rows("SELECT account_id FROM ledger.ledger_accounts")
    wealth.pyodbc.connect.assert_not_called()


def test_no_select_permission_rejected(wealth):
    conn, cursor = connection(wealth, object_permissions=["VIEW DEFINITION"])
    query = "SELECT account_id FROM ledger.ledger_accounts"
    with pytest.raises(RuntimeError):
        wealth._rows(query)
    assert not any(call.args[0] == query for call in cursor.execute.call_args_list)
    conn.close.assert_called_once()


def test_query_failure_after_permission_gate(wealth):
    conn, cursor = connection(wealth)
    query = "SELECT account_id FROM ledger.ledger_accounts"

    def execute(sql, *params):
        if sql == query:
            raise RuntimeError("sensitive-driver-error")

    cursor.execute.side_effect = execute
    with pytest.raises(RuntimeError, match="^Wealth SQL query failed$"):
        wealth._rows(query)
    conn.rollback.assert_called_once()
    conn.close.assert_called_once()
    cursor.close.assert_called_once()


def test_rollback_failure_still_closes(wealth):
    conn, cursor = connection(wealth)
    conn.rollback.side_effect = RuntimeError("rollback failure")
    with pytest.raises(RuntimeError, match="^Wealth SQL query failed$"):
        wealth._rows("SELECT account_id FROM ledger.ledger_accounts")
    conn.close.assert_called_once()
    cursor.close.assert_called_once()
    wealth.log.error.assert_called_once()


def test_connect_failure_sanitized(wealth):
    wealth.pyodbc.connect.side_effect = RuntimeError("sensitive-dsn")
    with pytest.raises(RuntimeError, match="^Wealth SQL query failed$"):
        wealth._rows("SELECT account_id FROM ledger.ledger_accounts")
    assert "sensitive-dsn" not in str(wealth.log.error.call_args)


def test_read_only_column_key_metadata_permissions_allowed(wealth):
    connection(wealth, database_permissions=[
        "CONNECT", "VIEW ANY COLUMN MASTER KEY DEFINITION",
        "VIEW ANY COLUMN ENCRYPTION KEY DEFINITION",
    ])
    assert wealth._rows("SELECT account_id FROM ledger.ledger_accounts") == [
        {"account_id": "test-account"}
    ]


def test_aggregates_keep_bigint_count_semantics(wealth):
    wealth._rows = Mock(return_value=[{"payment_intents": 2147483648,
                                      "liquidity_credits": 0, "market_orders": 0}])
    assert wealth.crypto_treasury_summary()["paymentIntents"] == 2147483648
    assert wealth._rows.call_args.args[0].count("COUNT_BIG(*)") == 3
    wealth._rows.return_value = []
    wealth.payments_summary()
    assert "COUNT_BIG(*)" in wealth._rows.call_args.args[0]


def test_payment_evidence_preserved(wealth):
    record = dict.fromkeys((
        "kore_id", "uetr", "transaction_type", "status", "visibility_state",
        "amount", "currency", "clearing_rail", "remittance_information",
        "creditor_bank_name", "creditor_account_number", "value_date", "settlement_date",
    ))
    record.update(amount=Decimal("123456789012345678901234567890.12345678"),
                  kore_id="test-evidence", creditor_account_number="test-12345678")
    wealth._rows = Mock(return_value=[record])
    payment = wealth.payments()[0]
    assert payment["amount"] == "123456789012345678901234567890.12345678"
    assert payment["koreId"] == "test-evidence"
    assert payment["creditorAccount"] == "****5678"
    record["amount"] = None
    assert wealth.payments()[0]["amount"] is None


def test_missing_summary_not_fabricated(wealth):
    wealth._rows = Mock(return_value=[])
    with pytest.raises(RuntimeError, match="summary row missing"):
        wealth.crypto_treasury_summary()


def app_source():
    return (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")


def test_configured_source_failure_does_not_fallback():
    source = ast.parse(app_source())
    function = next(node for node in source.body
                    if isinstance(node, ast.FunctionDef) and node.name == "_sql_domain")
    logger = Mock()
    namespace = {"_wealth_log": logger}
    exec(compile(ast.Module(body=[function], type_ignores=[]), "app.py", "exec"), namespace)
    reader = Mock(side_effect=RuntimeError("sensitive-dsn"))
    result = namespace["_sql_domain"]("accounts", "Accounts", "", reader)
    assert result["status"] == "error"
    assert "count" not in result
    assert "SQL Server" in result["source"]
    assert "sensitive-dsn" not in str(logger.error.call_args)


def test_money_display_does_not_coerce_to_float():
    source = app_source()
    for value in ("g.amount", "a.total", "p.amount", "e.amount", "it.balance"):
        assert f"Number({value})" not in source
        assert f"exactMoney({value})" in source
    assert "value==null?'Unavailable':value" in source


def test_service_configuration_parses():
    import yaml

    directory = Path(__file__).resolve().parents[1]
    documents = list(yaml.safe_load_all((directory / "k8s.yaml").read_text(encoding="utf-8")))
    deployment = next(document for document in documents if document["kind"] == "Deployment")
    environment = deployment["spec"]["template"]["spec"]["containers"][0]["env"]
    reference = next(item for item in environment
                     if item["name"] == "BANK_DASHBOARD_SQL_CONNECTION_STRING")
    assert reference["valueFrom"]["secretKeyRef"]["name"] == "bank-dashboard-sql"
    requirements = (directory / "requirements.txt").read_text(encoding="utf-8")
    assert "pyodbc>=5.1,<6" in requirements
    assert "psycopg" not in requirements
    dockerfile = (directory / "Dockerfile").read_text(encoding="utf-8")
    assert "msodbcsql18" in dockerfile
    assert "slim-bookworm" in dockerfile