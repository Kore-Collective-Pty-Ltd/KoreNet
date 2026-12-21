"""Azure SQL persistence for Scripts/fnb_integration_report.py (epic #7978).

Static/unit only: the registry is answered by a recording fake, the cluster
by a stubbed ``_run``. Nothing live is contacted.
"""

from __future__ import annotations

import base64
import re
import sys

import pytest
from Scripts.guards.check_no_postgres import FORBIDDEN_PYTHON_DRIVER
from _fnb_sql_fakes import (
    POSTGRES_DIALECT_MARKERS,
    SCRIPTS,
    SQL_ENV_VARS,
    FakeConnector,
    load_script,
)

report = load_script("fnb_integration_report_under_test", "fnb_integration_report.py")

NODE_COLS = (
    "node_id",
    "node_side",
    "environment",
    "region",
    "enabled",
    "production_enabled",
    "endpoint_host",
    "credential_reference",
    "certificate_reference",
)
BINDING_COLS = (
    "node_id",
    "vault_id",
    "currency",
    "permissions",
    "ledger_reference",
    "shadow_reference",
)
NODE_ROWS = [
    (
        "bankface.fnb.production.southafricanorth",
        "BANK_FACING",
        "production",
        "southafricanorth",
        True,
        False,
        None,
        "FNB-CLIENT-ID",
        "FNB-TRANSPORT-CERT-PFX",
    ),
    (
        "korenet.bank-rail.fnb.production.southafricanorth",
        "KORENET",
        "production",
        "southafricanorth",
        True,
        False,
        None,
        "FNB-CLIENT-ID",
        "FNB-TRANSPORT-CERT-PFX",
    ),
]
BINDING_ROWS = [
    (
        "korenet.bank-rail.fnb.production.southafricanorth",
        "FNB-ZAR-VAULT-TREASURY-627921",
        "ZAR",
        '["READ_LEDGER", "READ_BALANCE", "RECONCILE", "PUBLISH_LEDGER_EVENT"]',
        "korenet_fabric:CoreLedger",
        "korenet_fabric:railsync.bank_shadow_ledger",
    )
]
COUNTS = {
    "railsync.bank_shadow_ledger": 11,
    "railsync.bank_ledger_sync": 7,
    "railsync.bank_reconciliation": 5,
    "railsync.bank_node_readiness": 3,
}


def registry_responder(sql: str):
    if "FROM railsync.bank_agent_node" in sql:
        return NODE_COLS, NODE_ROWS
    if "FROM railsync.bank_vault_binding" in sql:
        return BINDING_COLS, BINDING_ROWS
    match = re.fullmatch(r"SELECT COUNT\(\*\) FROM (railsync\.\w+)", sql)
    if match:
        return ("",), [(COUNTS[match.group(1)],)]
    if "sys.indexes" in sql:
        return ("",), [(1,)]
    if "sys.triggers" in sql:
        return ("",), [(2,)]
    raise AssertionError(f"unexpected SQL: {sql}")


@pytest.fixture
def clean_sql_env(monkeypatch):
    for var in SQL_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    # to_pyodbc picks an installed ODBC driver; keep the test host-independent.
    monkeypatch.setattr(
        sys.modules["_sql_env"],
        "_pick_sql_driver",
        lambda: "ODBC Driver 18 for SQL Server",
    )


@pytest.fixture
def fake_sql(monkeypatch):
    connector = FakeConnector(registry_responder)
    monkeypatch.setattr(report, "sql_connect", connector)
    monkeypatch.setattr(report, "_conn_string", lambda: "DRIVER={fake};SERVER=x")
    return connector


def test_source_has_no_postgres_persistence() -> None:
    source = (SCRIPTS / "fnb_integration_report.py").read_text(encoding="utf-8")
    for marker in (
        FORBIDDEN_PYTHON_DRIVER,
        "mcp-postgres-db",
        "POSTGRES_CONNECTION_STRING",
        "pg_indexes",
        "pg_trigger",
        "korenet-copilot",
    ):
        assert marker not in source, marker


def test_conn_string_prefers_environment(monkeypatch, clean_sql_env) -> None:
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING",
        "Server=tcp:example.database.windows.net,1433;Database=KoreNetProd;"
        "User Id=u;Password=p;Encrypt=yes",
    )

    def no_kubectl(args):
        raise AssertionError("kubectl must not be consulted when env is set")

    monkeypatch.setattr(report, "_run", no_kubectl)
    conn = report._conn_string()
    assert conn is not None
    assert "DATABASE=KoreNetProd" in conn
    assert conn.upper().startswith("DRIVER=")


def test_conn_string_falls_back_to_korenet_secrets(monkeypatch, clean_sql_env) -> None:
    seen = []
    ado = (
        "Server=tcp:example.database.windows.net,1433;Database=KoreNetProd;"
        "User Id=u;Password=p"
    )

    def fake_run(args):
        seen.append(args)
        return base64.b64encode(ado.encode()).decode()

    monkeypatch.setattr(report, "_run", fake_run)
    conn = report._conn_string()
    assert conn is not None and "DATABASE=KoreNetProd" in conn
    (args,) = seen
    assert args[:5] == ["kubectl", "--context", "akskoreneet", "-n", "default"]
    assert "korenet-secrets" in args
    assert "jsonpath={.data.sql-connection-string}" in args


def test_conn_string_none_when_secret_unavailable(monkeypatch, clean_sql_env) -> None:
    monkeypatch.setattr(report, "_run", lambda args: "")
    assert report._conn_string() is None


def test_registry_unreachable_without_connection(monkeypatch) -> None:
    monkeypatch.setattr(report, "_conn_string", lambda: None)
    assert report.registry() == {"error": "registry unreachable"}


def test_registry_shape_is_preserved(fake_sql) -> None:
    out = report.registry()
    assert list(out) == [
        "nodes",
        "vaultBindings",
        "shadowLedgerEntries",
        "ledgerSyncAttempts",
        "reconciliations",
        "readinessSnapshots",
        "duplicatePostingGuard",
        "appendOnlyTriggers",
    ]
    assert out["nodes"] == [dict(zip(NODE_COLS, r)) for r in NODE_ROWS]
    assert out["vaultBindings"] == [
        {
            "node_id": "korenet.bank-rail.fnb.production.southafricanorth",
            "vault_id": "FNB-ZAR-VAULT-TREASURY-627921",
            "currency": "ZAR",
            "permissions": [
                "READ_LEDGER",
                "READ_BALANCE",
                "RECONCILE",
                "PUBLISH_LEDGER_EVENT",
            ],
            "ledger_reference": "korenet_fabric:CoreLedger",
            "shadow_reference": "korenet_fabric:railsync.bank_shadow_ledger",
        }
    ]
    assert out["shadowLedgerEntries"] == 11
    assert out["ledgerSyncAttempts"] == 7
    assert out["reconciliations"] == 5
    assert out["readinessSnapshots"] == 3
    assert out["duplicatePostingGuard"] is True
    assert out["appendOnlyTriggers"] == 2


def test_registry_session_is_read_only_and_tsql(fake_sql) -> None:
    report.registry()
    (conn,) = fake_sql.connections
    assert conn.commits == 0
    assert conn.rollbacks == 1
    assert conn.closed is True
    for sql, params in conn.executed:
        assert params is None
        assert re.match(r"^\s*SELECT\b", sql), sql
        for marker in POSTGRES_DIALECT_MARKERS:
            assert marker not in sql, (marker, sql)
    joined = "\n".join(fake_sql.statements)
    assert "N'bank_ledger_sync_single_posting_uq'" in joined
    assert "N'bank_shadow_ledger_immutable'" in joined
    assert "sys.trigger_events" in joined


def test_registry_rolls_back_on_failure(monkeypatch) -> None:
    def failing(sql):
        raise RuntimeError("boom")

    connector = FakeConnector(failing)
    monkeypatch.setattr(report, "sql_connect", connector)
    monkeypatch.setattr(report, "_conn_string", lambda: "DRIVER={fake};SERVER=x")
    with pytest.raises(RuntimeError):
        report.registry()
    (conn,) = connector.connections
    assert conn.commits == 0 and conn.rollbacks == 1 and conn.closed


def test_markdown_registry_section_unchanged(fake_sql) -> None:
    rendered = report.to_markdown(
        {
            "generatedAt": "2026-12-02T00:00:00+00:00",
            "cluster": report.CLUSTER,
            "namespace": report.NAMESPACE,
            "deployments": [],
            "korenetNode": {"state": "X", "productionReady": False},
            "bankFacingNode": {"state": "Y", "inboundAcceptingCallbacks": False},
            "registry": report.registry(),
            "configMapHygiene": {"clean": True},
        }
    )
    assert "- nodes registered: 2\n" in rendered
    assert "- vault bindings: 1\n" in rendered
    assert "- shadow ledger entries: 11\n" in rendered
    assert "- duplicate-posting guard index present: True\n" in rendered
    assert "- append-only triggers: 2/2\n" in rendered
