"""prepare_payroll_dispersal_pack reads the CRM roster from SQL Server only.

The prep step moves no money, but it is the roster source for the gated payroll
dispatch runbook, so it must read the canonical KoreNetProd table, never fall
back to a PostgreSQL driver, and refuse to run without a SQL Server connection.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
import types
from pathlib import Path

import pytest

_SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "Scripts"
    / "prepare_payroll_dispersal_pack.py"
)


@pytest.fixture()
def prep():
    spec = importlib.util.spec_from_file_location(
        "prepare_payroll_dispersal_pack", _SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Cursor:
    def __init__(self, log):
        self._log = log
        self.description = [("employee_id",), ("full_name",)]

    def execute(self, sql, params=None):
        self._log["sql"] = sql

    def fetchall(self):
        return [("EMP-001", "Test Person")]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _Connection:
    def __init__(self, log):
        self._log = log

    def cursor(self):
        return _Cursor(self._log)

    def close(self):
        self._log["closed"] = True


def _stub_sql_env(
    monkeypatch, log, connection_string="Server=tcp:unit.test;Database=KoreNetProd"
):
    stub = types.ModuleType("_sql_env")

    def sql_connection_string(env=None):
        log["env"] = env
        if connection_string is None:
            raise RuntimeError("no SQL Server connection string configured")
        return connection_string

    def connect(connstr=None, timeout=30, **_):
        log["connstr"] = connstr
        return _Connection(log)

    stub.sql_connection_string = sql_connection_string
    stub.connect = connect
    monkeypatch.setitem(sys.modules, "_sql_env", stub)


def test_reads_crm_schema_over_sql_server_and_closes_connection(prep, monkeypatch):
    log = {}
    _stub_sql_env(monkeypatch, log)

    rows = prep.fetch_crm_rows()

    assert rows == [{"employee_id": "EMP-001", "full_name": "Test Person"}]
    assert log["env"] == "KORENET_CRM_SQL_CONNECTION_STRING"
    assert "FROM crm.crm_payroll_employees" in log["sql"]
    assert "::" not in log["sql"], "PostgreSQL cast syntax must not reach SQL Server"
    assert log["closed"] is True


def test_refuses_to_run_without_a_sql_server_connection(prep, monkeypatch):
    log = {}
    _stub_sql_env(monkeypatch, log, connection_string=None)

    with pytest.raises(RuntimeError):
        prep.fetch_crm_rows()

    assert "connstr" not in log, "no connection may be attempted"


def test_imports_only_allowlisted_modules():
    # An allowlist rather than a deny-list of driver names: any database client
    # other than the SQL Server layer (_sql_env) fails here, named or not.
    allowed = {
        "__future__",
        "_sql_env",
        "contextlib",
        "datetime",
        "json",
        "korenet_infrastructure",
        "os",
        "pathlib",
        "sys",
        "uuid",
    }
    imported = set()
    for node in ast.walk(ast.parse(_SCRIPT.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported <= allowed, f"unexpected imports: {sorted(imported - allowed)}"
