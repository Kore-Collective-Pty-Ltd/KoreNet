"""Unit tests for Scripts/issue_koreone_employee_cards.py (Azure SQL persistence).

Mocks only: no database, kubectl or korecard-issuing call is ever made.
"""

from __future__ import annotations

import base64
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "Scripts" / "issue_koreone_employee_cards.py"
SCHEMA = REPO_ROOT / "db" / "azure-sql" / "010_consolidated.sql"

CONN_VARS = (
    "KORENET_CRM_SQL_CONNECTION_STRING",
    "KORENET_SQL_CONNECTION_STRING",
    "SQL_CONNECTION_STRING",
    "ConnectionStrings__SqlConnection",
    "ConnectionStrings__FabricSqlDb",
    "ConnectionStrings__KoreNetDb",
    "SQL_SERVER",
    "SQL_DATABASE",
)

FAKE_PAN = "4487250000001234"


@pytest.fixture()
def mod(monkeypatch):
    for var in CONN_VARS:
        monkeypatch.delenv(var, raising=False)
    spec = importlib.util.spec_from_file_location("issue_koreone_cards_ut", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def sql_env(mod):
    import _sql_env

    return _sql_env


def _no_kubectl(*_a, **_k):
    raise AssertionError("kubectl must not be called")


# --- source / dialect ------------------------------------------------------


def test_source_has_no_postgres_driver_or_secret():
    text = SCRIPT.read_text(encoding="utf-8")
    assert not re.search(r"\bpsycopg2?\b|\basyncpg\b", text)
    for legacy in (
        "mcp-postgres-db",
        "POSTGRES_CONNECTION_STRING",
        "KORENET_PG_CONNECTION_STRING",
        "KORENET_CRM_PG_CONNECTION_STRING",
        "CRM_DATABASE_URL",
    ):
        assert legacy not in text


def test_employee_query_is_tsql(mod):
    q = mod.EMPLOYEE_QUERY
    assert "[crm].[crm_payroll_employees]" in q
    assert "public." not in q
    assert not re.search(r"(?i)\bbtrim\b|\bilike\b|\blimit\b|::|\bnow\(\)", q)
    assert "LOWER(LTRIM(RTRIM([email]))) AS [email]" in q
    assert "COALESCE(NULLIF(LTRIM(RTRIM([currency])), N''), N'ZAR')" in q
    # Postgres compared case-sensitively; keep that on a CI server collation.
    assert "COLLATE Latin1_General_100_CS_AS = N'ACTIVE'" in q
    assert "%s" not in q and "$1" not in q


def test_employee_query_columns_exist_in_azure_sql_schema(mod):
    ddl = SCHEMA.read_text(encoding="utf-8")
    m = re.search(
        r"CREATE TABLE \[crm\]\.\[crm_payroll_employees\] \((.*?)\n\);",
        ddl,
        re.S,
    )
    assert m, "crm.crm_payroll_employees missing from db/azure-sql"
    columns = set(re.findall(r"^\s*\[(\w+)\]", m.group(1), re.M))
    used = set(re.findall(r"\[(\w+)\]", mod.EMPLOYEE_QUERY)) - {
        "crm",
        "crm_payroll_employees",
    }
    assert used <= columns, used - columns


# --- connection resolution --------------------------------------------------


def test_crm_specific_env_wins(mod, monkeypatch):
    monkeypatch.setenv("KORENET_CRM_SQL_CONNECTION_STRING", "Server=crm;Database=X")
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "Server=fleet;Database=Y")
    monkeypatch.setattr(mod.subprocess, "run", _no_kubectl)
    assert mod.connection_string() == "Server=crm;Database=X"


def test_fleet_env_fallback(mod, monkeypatch):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "Server=fleet;Database=Y")
    monkeypatch.setattr(mod.subprocess, "run", _no_kubectl)
    assert mod.connection_string() == "Server=fleet;Database=Y"


def test_legacy_pg_env_is_not_honoured(mod, monkeypatch):
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "postgresql://u@h/db")
    monkeypatch.setenv("CRM_DATABASE_URL", "postgresql://u@h/db")
    calls = []

    class _Proc:
        stdout = base64.b64encode(b"Server=tcp:k8s;Database=KoreNetProd")

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return _Proc()

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    assert mod.connection_string() == "Server=tcp:k8s;Database=KoreNetProd"
    assert len(calls) == 1


def test_kubectl_fallback_reads_korenet_secrets(mod, monkeypatch):
    seen = {}

    class _Proc:
        stdout = base64.b64encode(b"Server=tcp:k8s;Database=KoreNetProd\n")

    def fake_run(cmd, **kwargs):
        seen["cmd"] = cmd
        seen["kwargs"] = kwargs
        return _Proc()

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    assert mod.connection_string() == "Server=tcp:k8s;Database=KoreNetProd"
    cmd = seen["cmd"]
    assert cmd[0] == "kubectl"
    assert cmd[cmd.index("-n") + 1] == "default"
    assert "korenet-secrets" in cmd
    assert "jsonpath={.data.sql-connection-string}" in cmd
    assert "mcp-postgres-db" not in " ".join(cmd)
    assert seen["kwargs"].get("check") is True


def test_kubectl_empty_secret_fails_closed(mod, monkeypatch):
    class _Proc:
        stdout = b""

    monkeypatch.setattr(mod.subprocess, "run", lambda *a, **k: _Proc())
    with pytest.raises(RuntimeError, match="FAIL-CLOSED"):
        mod.connection_string()


@pytest.mark.parametrize(
    ("value", "expected"),
    [("", None), ("korenet_crm", None), (" KoreNetProd ", "KoreNetProd")],
)
def test_database_override(mod, value, expected):
    assert mod._database_override(value) == expected


# --- fetch_employees --------------------------------------------------------


class _FakeCursor:
    def __init__(self, conn):
        self.conn = conn
        self.description = [
            ("employee_id",),
            ("full_name",),
            ("email",),
            ("status",),
            ("currency",),
            ("kyc_status",),
            ("kore_id",),
        ]

    def execute(self, sql, params=None):
        self.conn.executed.append((sql, params))
        return self

    def fetchall(self):
        return [
            ("EMP001", "Ann One", "ann@korenet.cloud", "ACTIVE", "ZAR", None, "K1"),
            ("EMP002", "Bob Two", None, "ACTIVE", "USD", "APPROVED", None),
        ]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.conn.cursor_closed = True
        return False


class _FakeConn:
    def __init__(self):
        self.executed = []
        self.rolled_back = 0
        self.committed = 0
        self.closed = False
        self.cursor_closed = False

    def cursor(self):
        return _FakeCursor(self)

    def rollback(self):
        self.rolled_back += 1

    def commit(self):  # pragma: no cover - must never be called
        self.committed += 1

    def close(self):
        self.closed = True


def test_fetch_employees_reads_via_pyodbc_wrapper(mod, sql_env, monkeypatch):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "Server=s;Database=KoreNetProd")
    conn = _FakeConn()
    seen = {}

    def fake_connect(connstr=None, autocommit=False, timeout=30, database=None):
        seen.update(connstr=connstr, autocommit=autocommit, database=database)
        return conn

    monkeypatch.setattr(sql_env, "connect", fake_connect)
    rows = mod.fetch_employees("korenet_crm")

    assert rows == [
        {
            "employee_id": "EMP001",
            "full_name": "Ann One",
            "email": "ann@korenet.cloud",
            "status": "ACTIVE",
            "currency": "ZAR",
            "kyc_status": None,
            "kore_id": "K1",
        },
        {
            "employee_id": "EMP002",
            "full_name": "Bob Two",
            "email": None,
            "status": "ACTIVE",
            "currency": "USD",
            "kyc_status": "APPROVED",
            "kore_id": None,
        },
    ]
    assert seen == {
        "connstr": "Server=s;Database=KoreNetProd",
        "autocommit": False,
        "database": None,
    }
    assert conn.executed == [(mod.EMPLOYEE_QUERY, None)]
    assert conn.rolled_back == 1 and conn.committed == 0
    assert conn.closed and conn.cursor_closed


def test_fetch_employees_rolls_back_and_closes_on_error(mod, sql_env, monkeypatch):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "Server=s;Database=D")
    conn = _FakeConn()

    def boom(self, sql, params=None):
        raise RuntimeError("query failed")

    monkeypatch.setattr(_FakeCursor, "execute", boom)
    monkeypatch.setattr(sql_env, "connect", lambda *a, **k: conn)
    with pytest.raises(RuntimeError, match="query failed"):
        mod.fetch_employees()
    assert conn.rolled_back == 1 and conn.committed == 0 and conn.closed


def test_fetch_employees_passes_database_override(mod, sql_env, monkeypatch):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "Server=s;Database=D")
    seen = {}

    def fake_connect(connstr=None, autocommit=False, timeout=30, database=None):
        seen["database"] = database
        return _FakeConn()

    monkeypatch.setattr(sql_env, "connect", fake_connect)
    mod.fetch_employees("KoreNetProdReplica")
    assert seen["database"] == "KoreNetProdReplica"


# --- unchanged issuance behaviour (PCI + idempotency) -----------------------


def _employees():
    return [
        {
            "employee_id": "EMP001",
            "full_name": "Ann One",
            "email": "ann@korenet.cloud",
            "status": "ACTIVE",
            "currency": "ZAR",
            "kyc_status": None,
            "kore_id": "K1",
        },
        {
            "employee_id": "EMP002",
            "full_name": "Bob Two",
            "email": "bob@korenet.cloud",
            "status": "ACTIVE",
            "currency": "USD",
            "kyc_status": None,
            "kore_id": None,
        },
    ]


def test_main_issues_masks_pan_and_is_idempotent(mod, monkeypatch, tmp_path, capsys):
    out = tmp_path / "manifest.json"
    out.write_text(
        json.dumps(
            {"cards": {"EMP002": {"cardId": "card-existing", "status": "issued"}}}
        ),
        encoding="utf-8",
    )
    posts = []

    def fake_post(base, path, payload, cid):
        posts.append(path)
        if path == "/api/v1/cards":
            return {"card": {"aggregateId": "card-new"}}
        if path.endswith("/issue"):
            return {
                "card": {
                    "pan": FAKE_PAN,
                    "last4": FAKE_PAN[-4:],
                    "expiry": "12/29",
                    "scheme": "visa",
                    "currency": "ZAR",
                },
                "correlationId": cid,
            }
        raise AssertionError(f"unexpected POST {path}")

    seen_db = {}

    def fake_fetch(database=""):
        seen_db["database"] = database
        return _employees()

    monkeypatch.setattr(mod, "fetch_employees", fake_fetch)
    monkeypatch.setattr(mod, "_post", fake_post)
    monkeypatch.setattr(
        sys,
        "argv",
        ["issue", "--output", str(out), "--approved-by", "unit-test"],
    )

    assert mod.main() == 0
    stdout = capsys.readouterr().out
    manifest_text = out.read_text(encoding="utf-8")
    manifest = json.loads(manifest_text)

    assert seen_db["database"] == ""
    assert posts == ["/api/v1/cards", "/api/v1/cards/card-new/issue"]
    assert manifest["stats"]["issued"] == 1
    assert manifest["stats"]["skipped_existing"] == 1
    assert manifest["cards"]["EMP001"]["last4"] == "1234"
    assert manifest["cards"]["EMP002"]["cardId"] == "card-existing"
    assert FAKE_PAN not in manifest_text
    assert FAKE_PAN not in stdout
    assert "****1234" in stdout


def test_main_dry_run_makes_no_calls(mod, monkeypatch, tmp_path):
    out = tmp_path / "manifest.json"
    monkeypatch.setattr(mod, "fetch_employees", lambda database="": _employees())
    monkeypatch.setattr(mod, "_post", lambda *a, **k: pytest.fail("no POST on dry-run"))
    monkeypatch.setattr(
        sys,
        "argv",
        ["issue", "--output", str(out), "--approved-by", "t", "--dry-run"],
    )
    assert mod.main() == 0
    manifest = json.loads(out.read_text(encoding="utf-8"))
    assert manifest["stats"]["requested"] == 2
    assert manifest["cards"] == {}
