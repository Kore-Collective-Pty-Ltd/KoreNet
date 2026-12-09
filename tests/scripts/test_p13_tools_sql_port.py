"""Azure SQL port of the P13 tools (pg2sql wave 2).

Static/unit only: every database handle is a recording fake. Nothing live is
contacted and no ported script is run against a real system.

Covers:
  * Tools/db_probe_usd_zar.py            (read-only probe, exact Decimal)
  * Tools/financial_ssot.py              (read path ported; write path fail-closed)
  * Tools/bank-application-monitor/monitor.py (read-only CronJob monitor)
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import types
from decimal import Decimal
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOLS = REPO / "Tools"

# Legacy-dialect tokens that must not survive in emitted T-SQL.
PG_DIALECT = re.compile(
    r"->>|::\w|\bILIKE\b|\bNULLS\s+LAST\b|\bLIMIT\s+\d|\bto_regclass\b|%s|\bNOW\(\)|\bANY\(|ON\s+CONFLICT",
    re.I,
)


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


probe = _load("db_probe_usd_zar_under_test", TOOLS / "db_probe_usd_zar.py")
ssot = _load("financial_ssot_under_test", TOOLS / "financial_ssot.py")
monitor = _load(
    "bank_application_monitor_under_test",
    TOOLS / "bank-application-monitor" / "monitor.py",
)


class RecordingCursor:
    def __init__(self, responder):
        self.responder = responder
        self.calls: list[tuple[str, object]] = []
        self._rows: list = []

    def execute(self, sql, params=None, *rest):
        self.calls.append((sql, params))
        self._rows = list(self.responder(sql, params))
        return self

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def close(self):
        pass


# --------------------------------------------------------------------------
# db_probe_usd_zar.py
# --------------------------------------------------------------------------


def test_probe_queries_are_tsql_and_read_only():
    for q in (probe.Q_STD, probe.Q_ALT, probe.Q_EXISTS):
        assert not PG_DIALECT.search(q), q
        assert not re.search(r"\b(INSERT|UPDATE|DELETE|MERGE|DROP|ALTER)\b", q, re.I)
    assert "TOP (1000)" in probe.Q_STD and "TOP (1000)" in probe.Q_ALT


def test_probe_skips_absent_tables_and_keeps_exact_decimals():
    present = {"vaults"}

    def responder(sql, params):
        if sql == probe.Q_EXISTS:
            return [(1,)] if params[0] in present else [(None,)]
        if "FROM vaults" in sql and "available_balance, account_number FROM" in sql:
            return [
                ("V1", "FNB", "usd", Decimal("49000000.0100"), "ACC1"),
                ("V2", "FNB", "ZAR", Decimal("90000000.0000"), "ACC2"),
                ("V3", "FNB", "ZAR", Decimal("12.3400"), "ACC3"),
            ]
        raise AssertionError(f"unexpected query: {sql}")

    cur = RecordingCursor(responder)
    items = probe.probe_tables(cur)
    queried = [c[0] for c in cur.calls if c[0] != probe.Q_EXISTS]
    assert queried == [probe.Q_STD.format(table="vaults")]
    assert all(isinstance(i["available_balance"], Decimal) for i in items)

    picked = probe.pick_candidates(items)
    assert [x["vaultId"] for x in picked["usd_49m_candidates"]] == ["V1"]
    assert [x["vaultId"] for x in picked["zar_90m_candidates"]] == ["V2"]
    assert picked["usd_49m_candidates"][0]["available_balance"] == Decimal(
        "49000000.0100"
    )
    rendered = json.dumps(picked, default=probe._json_default)
    assert '"49000000.0100"' in rendered  # exact string, no float round-trip


def test_probe_rejects_legacy_multi_argument_cli(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["db_probe_usd_zar.py", "h", "1", "d", "u", "p"])
    with pytest.raises(SystemExit) as exc:
        probe.main()
    assert exc.value.code == 2


# --------------------------------------------------------------------------
# financial_ssot.py
# --------------------------------------------------------------------------


class FakeSsotConnection:
    def __init__(self, responder):
        self.cursor_obj = RecordingCursor(responder)

    def dict_cursor(self):
        return self.cursor_obj

    def cursor(self):
        return self.cursor_obj


def _patch_connect(monkeypatch, responder):
    fake = FakeSsotConnection(responder)

    from contextlib import contextmanager

    @contextmanager
    def fake_connect(database=None):
        yield fake

    monkeypatch.setattr(ssot, "connect", fake_connect)
    return fake


def test_ssot_list_records_emits_tsql_against_crm_schema(monkeypatch):
    rows = [
        {
            "record_id": "R1",
            "issuer": "Acme",
            "face_value": Decimal("1000000.0000"),
            "metadata": '{"bucket": "bonds"}',
            "issue_date": None,
            "maturity_date": None,
        }
    ]
    fake = _patch_connect(monkeypatch, lambda sql, params: rows)
    out = ssot.list_records(
        record_types=["BOND", "CORPORATE_NCD"], exclude_kore_issuer=True
    )

    sql, params = fake.cursor_obj.calls[0]
    assert "FROM crm.financial_ssot" in sql
    assert "record_type IN (?, ?)" in sql
    assert "LOWER(issuer) NOT LIKE ?" in sql
    assert "CASE WHEN face_value IS NULL THEN 1 ELSE 0 END" in sql
    assert not PG_DIALECT.search(sql), sql
    assert params == ("BOND", "CORPORATE_NCD", "%kore%")
    assert out[0]["metadata"] == {"bucket": "bonds"}
    assert out[0]["face_value"] == Decimal("1000000.0000")


def test_ssot_count_by_type(monkeypatch):
    fake = _patch_connect(monkeypatch, lambda sql, params: [("BOND", 3), ("NCD", 5)])
    assert ssot.count_by_type() == {"BOND": 3, "NCD": 5}
    assert "FROM crm.financial_ssot" in fake.cursor_obj.calls[0][0]


def test_ssot_write_path_is_fail_closed_but_dry_run_still_counts():
    rec = {"record_id": "R1"}
    assert ssot.upsert_record(rec, dry_run=True) == "R1"
    assert ssot.upsert_many([rec, rec], dry_run=True) == 2
    assert ssot.upsert_many([], dry_run=False) == 0
    with pytest.raises(RuntimeError, match="EXCLUDED-UNGATED-FINANCIAL-WRITE"):
        ssot.upsert_record(rec)
    with pytest.raises(RuntimeError, match="EXCLUDED-UNGATED-FINANCIAL-WRITE"):
        ssot.upsert_many([rec])
    with pytest.raises(RuntimeError, match="178_tools_node_python.sql"):
        ssot.ensure_schema()


def test_ssot_builders_keep_money_exact(tmp_path):
    por = tmp_path / "por.json"
    por.write_text(
        json.dumps(
            {
                "vaults": [
                    {"vault_id": "V1", "amount": 0.1},
                    {"vault_id": "V2", "amount": "7777777.77"},
                ]
            }
        ),
        encoding="utf-8",
    )
    rows = ssot.records_from_vault_por(por)
    assert rows[0]["amount"] == Decimal("0.1")  # not 0.1000000000000000055511...
    assert rows[1]["amount"] == Decimal("7777777.77")
    assert all(isinstance(r["face_value"], Decimal) for r in rows)


def test_ssot_compat_alias_for_existing_callers():
    assert ssot.require_postgres is ssot.require_sql


def test_ssot_migration_file_exists_and_is_idempotent():
    ddl = (REPO / "db" / "azure-sql" / "178_tools_node_python.sql").read_text(
        encoding="utf-8"
    )
    assert "IF OBJECT_ID(N'crm.financial_ssot', N'U') IS NULL" in ddl
    assert "DECIMAL(24, 4)" in ddl
    assert "ISJSON([metadata])" in ddl


# --------------------------------------------------------------------------
# bank-application-monitor/monitor.py
# --------------------------------------------------------------------------


class FakePyodbc(types.ModuleType):
    def __init__(self, responder):
        super().__init__("pyodbc")
        self.responder = responder
        self.connect_calls: list = []
        self.cursor_obj = RecordingCursor(responder)

    def drivers(self):
        return [
            "SQL Server",
            "ODBC Driver 17 for SQL Server",
            "ODBC Driver 18 for SQL Server",
        ]

    def connect(self, odbc, **kwargs):
        self.connect_calls.append((odbc, kwargs))
        outer = self

        class Conn:
            def cursor(self):
                return outer.cursor_obj

            def close(self):
                pass

        return Conn()


def _monitor_responder(sql, params):
    if sql.startswith("SELECT OBJECT_ID"):
        return [(1,)] if params[0] == "fabric.bank_applications" else [(None,)]
    if "INFORMATION_SCHEMA.COLUMNS" in sql:
        return [
            ("ApplicationId",),
            ("InstitutionName",),
            ("Status",),
            ("SubmittedByEmail",),
            ("CreatedAt",),
        ]
    if sql.startswith("SELECT COUNT(*)"):
        return [(2,)]
    if sql.startswith("SELECT TOP (25)"):
        return [("Bank A",), ("Bank B",)]
    raise AssertionError(sql)


def test_monitor_sql_auth_connection_is_read_intent_and_tls(monkeypatch):
    fake = FakePyodbc(_monitor_responder)
    odbc, attrs = monitor._odbc_connection(
        "Server=tcp:x.database.windows.net,1433;Database=KoreNetProd;User Id=u;Password=p;Encrypt=True",
        fake,
    )
    assert attrs is None
    assert "DRIVER={ODBC Driver 18 for SQL Server}" in odbc
    assert "SERVER=x.database.windows.net,1433" in odbc
    assert "ApplicationIntent=ReadOnly" in odbc and "Encrypt=yes" in odbc
    assert "TrustServerCertificate=no" in odbc


def test_monitor_token_auth_when_no_credentials(monkeypatch):
    monkeypatch.setenv("KORENET_SQL_ACCESS_TOKEN", "tok")
    fake = FakePyodbc(_monitor_responder)
    odbc, attrs = monitor._odbc_connection(
        "Server=tcp:x.database.windows.net;Database=KoreNetProd;Authentication=Active Directory Default",
        fake,
    )
    assert attrs and 1256 in attrs
    assert "UID=" not in odbc and "Authentication=" not in odbc


def test_monitor_main_counts_with_tsql_only(monkeypatch, capsys):
    fake = FakePyodbc(_monitor_responder)
    monkeypatch.setitem(sys.modules, "pyodbc", fake)
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING",
        "Server=x;Database=KoreNetProd;User Id=u;Password=p",
    )
    monkeypatch.delenv("MSTEAMS_NOTIFY_URL", raising=False)
    assert monitor.main() == 0

    sqls = [c[0] for c in fake.cursor_obj.calls]
    for sql in sqls:
        assert not PG_DIALECT.search(sql), sql
        assert not re.search(r"\b(INSERT|UPDATE|DELETE|MERGE|DROP|ALTER)\b", sql, re.I)
    count_sql = next(s for s in sqls if s.startswith("SELECT COUNT(*)"))
    assert "FROM [fabric].[bank_applications]" in count_sql
    assert "LOWER([Status]) NOT IN (?,?,?,?,?)" in count_sql
    top_sql = next(s for s in sqls if s.startswith("SELECT TOP (25)"))
    assert (
        "ORDER BY CASE WHEN [CreatedAt] IS NULL THEN 1 ELSE 0 END, [CreatedAt] DESC"
        in top_sql
    )
    assert fake.connect_calls[0][1]["autocommit"] is True

    err = capsys.readouterr().err
    event = json.loads(err.strip().splitlines()[-1])
    assert event["event"] == "NEW_INBOUND_APPLICATIONS"
    assert event["pendingTotal"] == 2
    assert event["bankInstitutions"] == ["Bank A", "Bank B"]
    assert "Password" not in err and "p;" not in err


def test_monitor_fails_closed_without_sql_connection(monkeypatch, capsys):
    for var in (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "ConnectionStrings__FabricSqlDb",
    ):
        monkeypatch.delenv(var, raising=False)
    assert monitor.main() == 2
    assert "MONITOR_MISCONFIGURED" in capsys.readouterr().err


def test_monitor_quotes_identifiers():
    assert monitor._q("we]ird") == "[we]]ird]"
