"""Azure SQL persistence for Scripts/register_fnb_agent_nodes.py (epic #7978).

Static/unit only: the registry is a recording fake and kubectl is stubbed.
Nothing live is contacted and the script is never run against a database.
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
import uuid

import pytest
from Scripts.guards.check_no_postgres import FORBIDDEN_PYTHON_DRIVER
from _fnb_sql_fakes import (
    POSTGRES_DIALECT_MARKERS,
    SCRIPTS,
    SQL_ENV_VARS,
    FakeConnector,
    load_script,
)

reg = load_script("register_fnb_agent_nodes_under_test", "register_fnb_agent_nodes.py")

READBACK_NODES = [
    (reg.BANK_NODE_ID, "BANK_FACING", True, False, None),
    (reg.KORENET_NODE_ID, "KORENET", True, False, None),
]
READBACK_BINDINGS = [
    (
        reg.KORENET_NODE_ID,
        reg.VAULT_BINDING["vault_id"],
        "ZAR",
        json.dumps(reg.VAULT_BINDING["permissions"]),
    )
]


def responder(sql: str):
    if sql.lstrip().startswith("MERGE"):
        return None, []
    if "FROM railsync.bank_agent_node" in sql:
        return ("node_id", "node_side", "enabled", "production_enabled", "x"), list(
            READBACK_NODES
        )
    if "FROM railsync.bank_vault_binding" in sql:
        return ("node_id", "vault_id", "currency", "permissions"), list(
            READBACK_BINDINGS
        )
    raise AssertionError(f"unexpected SQL: {sql}")


@pytest.fixture
def clean_sql_env(monkeypatch):
    for var in SQL_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(
        sys.modules["_sql_env"],
        "_pick_sql_driver",
        lambda: "ODBC Driver 18 for SQL Server",
    )


@pytest.fixture
def applied(monkeypatch, capsys):
    connector = FakeConnector(responder)
    monkeypatch.setattr(reg, "sql_connect", connector)
    monkeypatch.setattr(reg, "connection_string", lambda: "DRIVER={fake};SERVER=x")
    monkeypatch.setattr(sys, "argv", ["register_fnb_agent_nodes.py", "--apply"])
    assert reg.main() == 0
    return connector, json.loads(capsys.readouterr().out)


def test_source_has_no_postgres_persistence() -> None:
    source = (SCRIPTS / "register_fnb_agent_nodes.py").read_text(encoding="utf-8")
    for marker in (
        FORBIDDEN_PYTHON_DRIVER,
        "mcp-postgres-db",
        "POSTGRES_CONNECTION_STRING",
        "ON CONFLICT",
        "EXCLUDED.",
        "korenet-copilot",
    ):
        assert marker not in source, marker


def test_placeholders_match_parameter_counts() -> None:
    assert reg.NODE_UPSERT_SQL.count("?") == 12
    assert reg.VAULT_BINDING_UPSERT_SQL.count("?") == 10
    for sql in (reg.NODE_UPSERT_SQL, reg.VAULT_BINDING_UPSERT_SQL):
        assert "WITH (HOLDLOCK)" in sql
        assert sql.rstrip().endswith(";")
        for marker in POSTGRES_DIALECT_MARKERS:
            assert marker not in sql, marker


def test_node_upsert_semantics_preserved() -> None:
    sql = reg.NODE_UPSERT_SQL
    matched = sql.split("WHEN MATCHED THEN UPDATE SET", 1)[1].split("WHEN NOT", 1)[0]
    updated = set(re.findall(r"\[?(\w+)\]?\s*=", matched))
    # Exactly the columns the PostgreSQL ON CONFLICT clause refreshed.
    assert updated == {
        "capabilities",
        "schema_versions",
        "cluster",
        "namespace",
        "credential_reference",
        "certificate_reference",
        "enabled",
    }
    assert "production_enabled" not in matched
    inserted = sql.split("WHEN NOT MATCHED THEN INSERT", 1)[1]
    assert "N'First National Bank (FirstRand Bank Limited)'" in inserted
    assert "N'FIRNZAJJ'" in inserted
    assert "N'korenet.bank-rail', N'v1'" in inserted
    # enabled=true, production_enabled=false, registered_at stamped explicitly.
    assert re.search(r"1,\s*0,\s*SYSUTCDATETIME\(\)", inserted)


def test_vault_binding_upsert_semantics_preserved() -> None:
    sql = reg.VAULT_BINDING_UPSERT_SQL
    assert re.search(
        r"ON t\.node_id = s\.node_id AND t\.vault_id = s\.vault_id "
        r"AND t\.currency = s\.currency",
        sql,
    )
    matched = sql.split("WHEN MATCHED THEN UPDATE SET", 1)[1].split("WHEN NOT", 1)[0]
    assert set(re.findall(r"\[?(\w+)\]?\s*=", matched)) == {
        "permissions",
        "reconciliation_policy",
    }
    assert "SYSUTCDATETIME()" in sql.split("WHEN NOT MATCHED THEN INSERT", 1)[1]


def test_dry_run_never_connects(monkeypatch, capsys) -> None:
    def boom(*a, **k):
        raise AssertionError("dry run must not connect")

    monkeypatch.setattr(reg, "sql_connect", boom)
    monkeypatch.setattr(reg, "connection_string", boom)
    monkeypatch.setattr(sys, "argv", ["register_fnb_agent_nodes.py"])
    assert reg.main() == 0
    out = json.loads(capsys.readouterr().out)
    assert out == {
        "wouldRegister": [reg.KORENET_NODE_ID, reg.BANK_NODE_ID],
        "vaultBinding": reg.VAULT_BINDING,
    }


def test_apply_writes_in_one_committed_transaction(applied) -> None:
    connector, _ = applied
    write, read = connector.connections
    assert write.commits == 1 and write.rollbacks == 0
    merges = [(sql, p) for sql, p in write.executed]
    assert len(merges) == 3

    for (sql, params), node in zip(merges[:2], reg.NODES):
        assert sql is reg.NODE_UPSERT_SQL
        assert params == (
            node["node_id"],
            node["node_side"],
            reg.ENVIRONMENT,
            reg.REGION,
            reg.TENANT_ID,
            reg.CLUSTER,
            reg.NAMESPACE,
            json.dumps(reg.CAPABILITIES),
            json.dumps(reg.SCHEMA_VERSIONS),
            None,
            "FNB-CLIENT-ID",
            "FNB-TRANSPORT-CERT-PFX",
        )

    sql, params = merges[2]
    assert sql is reg.VAULT_BINDING_UPSERT_SQL
    uuid.UUID(params[0])
    assert params[1:] == (
        reg.KORENET_NODE_ID,
        "FNB-ZAR-VAULT-TREASURY-627921",
        "ZAR",
        reg.ENVIRONMENT,
        "korenet_fabric:CoreLedger",
        "korenet_fabric:railsync.bank_shadow_ledger",
        "FNB-ZAR-SETTLEMENT",
        json.dumps(
            ["READ_LEDGER", "READ_BALANCE", "RECONCILE", "PUBLISH_LEDGER_EVENT"]
        ),
        json.dumps(reg.VAULT_BINDING["reconciliation_policy"]),
    )
    # Least privilege is unchanged: money-moving permissions are never granted.
    assert "REQUEST_POSTING" not in params[8]
    assert "REQUEST_SETTLEMENT" not in params[8]


def test_readback_is_rolled_back_and_output_unchanged(applied) -> None:
    connector, out = applied
    _, read = connector.connections
    assert read.commits == 0 and read.rollbacks == 1 and read.closed
    for sql, params in read.executed:
        assert params is None
        assert sql.lstrip().startswith("SELECT")
        for marker in POSTGRES_DIALECT_MARKERS:
            assert marker not in sql, marker
    assert out == {
        "nodes": [
            {
                "nodeId": reg.BANK_NODE_ID,
                "side": "BANK_FACING",
                "enabled": True,
                "productionEnabled": False,
                "endpointHost": None,
            },
            {
                "nodeId": reg.KORENET_NODE_ID,
                "side": "KORENET",
                "enabled": True,
                "productionEnabled": False,
                "endpointHost": None,
            },
        ],
        "vaultBindings": [
            {
                "nodeId": reg.KORENET_NODE_ID,
                "vaultId": "FNB-ZAR-VAULT-TREASURY-627921",
                "currency": "ZAR",
                "permissions": [
                    "READ_LEDGER",
                    "READ_BALANCE",
                    "RECONCILE",
                    "PUBLISH_LEDGER_EVENT",
                ],
            }
        ],
    }


def test_connection_string_prefers_environment(monkeypatch, clean_sql_env) -> None:
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING",
        "Server=tcp:example.database.windows.net,1433;Database=KoreNetProd;"
        "User Id=u;Password=p",
    )

    def no_kubectl(*a, **k):
        raise AssertionError("kubectl must not be consulted when env is set")

    monkeypatch.setattr(reg.subprocess, "run", no_kubectl)
    conn = reg.connection_string()
    assert conn.startswith("DRIVER=") and "DATABASE=KoreNetProd" in conn


def test_connection_string_falls_back_to_korenet_secrets(
    monkeypatch, clean_sql_env
) -> None:
    seen = []
    ado = "Server=tcp:example.database.windows.net,1433;Database=KoreNetProd;User Id=u"

    def fake_run(args, **kwargs):
        seen.append((args, kwargs))
        return subprocess.CompletedProcess(
            args, 0, stdout=base64.b64encode(ado.encode()).decode(), stderr=""
        )

    monkeypatch.setattr(reg.subprocess, "run", fake_run)
    conn = reg.connection_string()
    assert "DATABASE=KoreNetProd" in conn
    ((args, kwargs),) = seen
    assert kwargs["check"] is True
    assert args == [
        "kubectl",
        "--context",
        "akskoreneet",
        "-n",
        "default",
        "get",
        "secret",
        "korenet-secrets",
        "-o",
        "jsonpath={.data.sql-connection-string}",
    ]


def test_connection_string_fails_closed_on_empty_secret(
    monkeypatch, clean_sql_env
) -> None:
    monkeypatch.setattr(
        reg.subprocess,
        "run",
        lambda args, **k: subprocess.CompletedProcess(args, 0, stdout="", stderr=""),
    )
    with pytest.raises(RuntimeError, match="FAIL-CLOSED"):
        reg.connection_string()
