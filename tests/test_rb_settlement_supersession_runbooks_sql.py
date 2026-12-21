"""Azure SQL persistence for the settlement supersession / identity runbooks.

Covers RB-SETTLEMENT-DUAL-RAIL-SUPERSESSION-001, RB-SETTLEMENT-IDENTITY-REPAIR-001
and RB-SETTLEMENT-SUPERSESSION-001 after the PostgreSQL retirement (epic #7978).

Everything runs against an in-memory fake connection: nothing here opens a
socket, calls kubectl, or touches a live database. The tests pin that

* every statement is T-SQL (no legacy driver paramstyle, arrays, casts or btrim),
  carries exactly as many ``?`` markers as bound parameters, and targets the
  Azure SQL schemas (``fabric.settlement_transactions``,
  ``kore_control.settlement_supersession``);
* the autonomy latch is read with the MSSQL locking read inside the same
  transaction as the write;
* the confirmation gate, latch gate, idempotency/chain refusals and rowcount
  check still fail closed and roll back;
* amounts reach the INSERT as the exact ``Decimal`` read from the ledger;
* credentials resolve from the shared helper / ``default/korenet-secrets``
  (``sql-connection-string``) and never from the retired Postgres secret.
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from Scripts.guards.check_no_postgres import FORBIDDEN_PYTHON_DRIVER

import Scripts._sql_env as sql_env
from Scripts import rb_settlement_dual_rail_supersession_001 as dual
from Scripts import rb_settlement_identity_repair_001 as ident
from Scripts import rb_settlement_supersession_001 as sup

REPO = Path(__file__).resolve().parents[1]
MODULES = (dual, ident, sup)

_PG_ISMS = re.compile(
    r"%s|%\(|=\s*ANY\s*\(|::|\bbtrim\b|\bEXTRACT\s*\(|FOR SHARE|\bILIKE\b"
    r"|\bNOW\(\)|\bLIMIT\b|\bRETURNING\b|ON CONFLICT|\bpublic\.",
    re.I,
)

_ARMED = ("ARMED", datetime(2026, 12, 1, tzinfo=timezone.utc), "owner", None)
_ACTIVATED = ("ACTIVATED", datetime(2026, 12, 1, tzinfo=timezone.utc), "owner", "stop")

ID_K1 = "11111111-1111-4111-8111-111111111111"
ID_O1 = "22222222-2222-4222-8222-222222222222"
ID_K2 = "33333333-3333-4333-8333-333333333333"
ID_O2 = "44444444-4444-4444-8444-444444444444"
UETR_A = "c0ffee00-1234-4abc-8def-0123456789ab"
UETR_B = "deadbeef-1234-4abc-8def-0123456789ab"


class FakeCursor:
    """Routes statements to canned results and records everything executed."""

    def __init__(self, router):
        self._router = router
        self.executed: list[tuple[str, tuple]] = []
        self._rows: list = []
        self.rowcount = -1
        self.closed = False

    def execute(self, sql, params=None):
        bound = tuple(params) if params is not None else ()
        self.executed.append((sql, bound))
        rows, rowcount = self._router(sql, bound)
        self._rows = list(rows)
        self.rowcount = rowcount
        return self

    def fetchall(self):
        rows, self._rows = self._rows, []
        return rows

    def fetchone(self):
        return self._rows.pop(0) if self._rows else None

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class FakeConn:
    """Mirrors Scripts._sql_env._CompatConnection transaction semantics."""

    def __init__(self, router):
        self.cursor_obj = FakeCursor(router)
        self.commits = 0
        self.rollbacks = 0
        self.closed = False

    def cursor(self):
        return self.cursor_obj

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.commit()
        else:
            self.rollback()
        return False

    @property
    def statements(self) -> list[str]:
        return [s for s, _ in self.cursor_obj.executed]

    def writes(self) -> list[tuple[str, tuple]]:
        return [
            (s, p)
            for s, p in self.cursor_obj.executed
            if re.match(r"\s*(INSERT|UPDATE|DELETE|MERGE)\b", s, re.I)
        ]


def _latch_rows(sql, latch_row):
    if "autonomy_latch" in sql:
        if "FOR SHARE" in sql:
            raise AssertionError("PostgreSQL latch read issued against Azure SQL")
        assert "UPDLOCK" in sql and "HOLDLOCK" in sql
        return [latch_row] if latch_row else []
    return None


def _assert_tsql(conn: FakeConn) -> None:
    assert conn.cursor_obj.executed, "nothing was executed"
    for sql, params in conn.cursor_obj.executed:
        assert not _PG_ISMS.search(sql), f"PostgreSQL construct in: {sql}"
        assert sql.count("?") == len(params), f"marker/param mismatch in: {sql}"
        # The shared helper's legacy driver paramstyle shim must leave native T-SQL
        # (including LIKE '...%' literals) byte-for-byte unchanged.
        translated, _ = sql_env._CompatCursor._translate(sql, params or None)
        assert translated == sql, f"_sql_env would rewrite: {sql}"
        if "settlement_transactions" in sql:
            assert len(re.findall(r"\bsettlement_transactions\b", sql)) == len(
                re.findall(r"\bfabric\.settlement_transactions\b", sql)
            ), f"unqualified settlement_transactions in: {sql}"


@pytest.fixture
def no_sql_env(monkeypatch):
    for var in (*sql_env._CONN_VARS, "SQL_SERVER", "SQL_DATABASE"):
        monkeypatch.delenv(var, raising=False)


def _install(monkeypatch, module, router) -> FakeConn:
    conn = FakeConn(router)
    monkeypatch.setattr(module, "_connect", lambda: conn)
    return conn


# --------------------------------------------------------------------------- #
# source-level guards
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("module", MODULES, ids=lambda m: m.RUNBOOK_ID)
def test_no_postgres_dependency_remains(module):
    source = Path(module.__file__).read_text(encoding="utf-8")
    for forbidden in (
        FORBIDDEN_PYTHON_DRIVER,
        "mcp-postgres-db",
        "POSTGRES_CONNECTION_STRING",
        "korenet-copilot",
    ):
        assert forbidden not in source, forbidden
    assert module.DATABASE == "KoreNetProd"
    assert (module.SECRET_NAMESPACE, module.SECRET_NAME, module.SECRET_KEY) == (
        "default",
        "korenet-secrets",
        "sql-connection-string",
    )


@pytest.mark.parametrize("module", MODULES, ids=lambda m: m.RUNBOOK_ID)
def test_confirmation_phrase_unchanged(module):
    assert module.CONFIRMATION == f"CONFIRM RUNBOOK EXECUTION: {module.RUNBOOK_ID}"


# --------------------------------------------------------------------------- #
# connection resolution (fail closed, never Postgres)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("module", MODULES, ids=lambda m: m.RUNBOOK_ID)
def test_env_connection_string_wins_without_kubectl(module, monkeypatch, no_sql_env):
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING", "Server=tcp:x,1433;Database=KoreNetProd"
    )

    def _no_kubectl(*a, **k):
        raise AssertionError("kubectl must not be called when env resolves")

    monkeypatch.setattr(module.subprocess, "run", _no_kubectl)
    assert module._connection_string() == "Server=tcp:x,1433;Database=KoreNetProd"


@pytest.mark.parametrize("module", MODULES, ids=lambda m: m.RUNBOOK_ID)
def test_falls_back_to_korenet_secrets(module, monkeypatch, no_sql_env):
    seen: dict = {}
    value = "Server=tcp:sql.example,1433;Database=KoreNetProd;Authentication=x"

    def _fake_run(cmd, **kwargs):
        seen["cmd"] = cmd
        payload = {
            "data": {"sql-connection-string": base64.b64encode(value.encode()).decode()}
        }
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload))

    monkeypatch.setattr(module.subprocess, "run", _fake_run)
    assert module._connection_string() == value
    cmd = seen["cmd"]
    assert cmd[cmd.index("-n") + 1] == "default"
    assert "korenet-secrets" in cmd and "mcp-postgres-db" not in cmd


@pytest.mark.parametrize("module", MODULES, ids=lambda m: m.RUNBOOK_ID)
def test_missing_secret_key_fails_closed(module, monkeypatch, no_sql_env):
    payload = {"data": {"other-key": base64.b64encode(b"s3cr3t-value").decode()}}
    monkeypatch.setattr(
        module.subprocess,
        "run",
        lambda cmd, **k: subprocess.CompletedProcess(
            cmd, 0, stdout=json.dumps(payload)
        ),
    )
    with pytest.raises(RuntimeError, match="FAIL-CLOSED") as info:
        module._connection_string()
    assert "s3cr3t" not in str(info.value)


@pytest.mark.parametrize("module", MODULES, ids=lambda m: m.RUNBOOK_ID)
def test_postgres_uri_is_refused(module, monkeypatch, no_sql_env):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "postgresql://u:p@h/db")
    with pytest.raises(RuntimeError, match="PostgreSQL is retired"):
        module._connection_string()


@pytest.mark.parametrize("module", MODULES, ids=lambda m: m.RUNBOOK_ID)
def test_connect_pins_database_and_uses_shared_helper(module, monkeypatch):
    calls: dict = {}
    monkeypatch.setattr(module, "_connection_string", lambda: "Server=s;Database=d")
    monkeypatch.setattr(sql_env, "to_pyodbc", lambda cs: f"ODBC[{cs}]")

    def _fake_connect(connstr, **kwargs):
        calls["connstr"], calls["kwargs"] = connstr, kwargs
        return "conn"

    monkeypatch.setattr(sql_env, "connect", _fake_connect)
    assert module._connect() == "conn"
    assert calls["connstr"] == "ODBC[Server=s;Database=d]"
    assert calls["kwargs"]["database"] == "KoreNetProd"
    assert calls["kwargs"].get("autocommit", False) is False


# --------------------------------------------------------------------------- #
# RB-SETTLEMENT-DUAL-RAIL-SUPERSESSION-001
# --------------------------------------------------------------------------- #

_DUAL_PAIR = (
    ID_K1,
    ID_O1,
    "ZAR",
    Decimal("1500000000000.00"),
    "1234567890",
    "The 4One7 Movement NPC",
    "Capitec",
    None,
    UETR_A,
    Decimal("1.000000"),
)


def _dual_router(match_rows, existing=(), latch=_ARMED):
    def route(sql, params):
        latch_result = _latch_rows(sql, latch)
        if latch_result is not None:
            return latch_result, -1
        if "JOIN fabric.settlement_transactions o" in sql:
            assert params == (dual.WINDOW_SECONDS,)
            return match_rows, -1
        if sql.lstrip().startswith("SELECT duplicate_id, authoritative_id"):
            assert params[0] == params[1]
            assert all(isinstance(json.loads(p), list) for p in params)
            return list(existing), -1
        if sql.lstrip().startswith("INSERT INTO kore_control.settlement_supersession"):
            return [], 1
        raise AssertionError(f"unexpected statement: {sql}")

    return route


def test_dual_rail_dry_run_is_read_only(monkeypatch, capsys):
    conn = _install(monkeypatch, dual, _dual_router([_DUAL_PAIR]))
    assert dual.main([]) == 0
    assert conn.writes() == []
    assert not any("autonomy_latch" in s for s in conn.statements)
    _assert_tsql(conn)
    assert conn.closed
    assert "DRY RUN" in capsys.readouterr().out


def test_dual_rail_match_sql_is_exact_tsql():
    sql = dual._MATCH
    assert "DATEDIFF_BIG(MICROSECOND, k.created_at, o.created_at)" in sql
    assert "CAST(? AS bigint) * 1000000" in sql
    assert "LIKE 'KORE%'" in sql and "LIKE 'OB-%'" in sql
    assert "TRIM(k.account_number) <> ''" in sql
    assert sql.count("COLLATE Latin1_General_100_BIN2") >= 6


def test_dual_rail_execute_without_confirmation_refuses(monkeypatch, capsys):
    conn = _install(monkeypatch, dual, _dual_router([_DUAL_PAIR]))
    assert dual.main(["--execute", "--confirm", "yes please"]) == 1
    assert conn.writes() == []
    assert conn.commits == 0 and conn.rollbacks == 1
    assert "REFUSED" in capsys.readouterr().err


def test_dual_rail_execute_records_exact_decimal(monkeypatch):
    conn = _install(monkeypatch, dual, _dual_router([_DUAL_PAIR]))
    assert dual.main(["--execute", "--confirm", dual.CONFIRMATION]) == 0
    _assert_tsql(conn)
    statements = conn.statements
    latch_at = next(i for i, s in enumerate(statements) if "autonomy_latch" in s)
    check_at = next(
        i
        for i, s in enumerate(statements)
        if "SELECT duplicate_id, authoritative_id" in s
    )
    assert latch_at < check_at
    ((sql, params),) = conn.writes()
    assert "recorded_at_utc" in sql and "SYSUTCDATETIME()" in sql
    assert params == (
        ID_O1,
        ID_K1,
        UETR_A,
        "ZAR",
        Decimal("1500000000000.00"),
        dual.REASON,
        f"runbook:{dual.RUNBOOK_ID}",
    )
    assert type(params[4]) is Decimal
    _, check_params = conn.cursor_obj.executed[check_at]
    assert json.loads(check_params[0]) == [ID_O1, ID_K1]
    assert conn.commits >= 1 and conn.rollbacks == 0 and conn.closed


def test_dual_rail_latch_not_armed_halts(monkeypatch, capsys):
    conn = _install(monkeypatch, dual, _dual_router([_DUAL_PAIR], latch=_ACTIVATED))
    assert dual.main(["--execute", "--confirm", dual.CONFIRMATION]) == 1
    assert conn.writes() == [] and conn.rollbacks == 1
    assert "HALTED" in capsys.readouterr().err


def test_dual_rail_absent_latch_halts(monkeypatch):
    conn = _install(monkeypatch, dual, _dual_router([_DUAL_PAIR], latch=None))
    assert dual.main(["--execute", "--confirm", dual.CONFIRMATION]) == 1
    assert conn.writes() == []


def test_dual_rail_already_recorded_refuses(monkeypatch, capsys):
    conn = _install(
        monkeypatch, dual, _dual_router([_DUAL_PAIR], existing=[(ID_O1, ID_K1)])
    )
    assert dual.main(["--execute", "--confirm", dual.CONFIRMATION]) == 1
    assert conn.writes() == [] and conn.rollbacks == 1
    assert "already appear" in capsys.readouterr().err


def test_dual_rail_no_op_write_refused(monkeypatch, capsys):
    conn = _install(monkeypatch, dual, _dual_router([]))
    assert dual.main(["--execute", "--confirm", dual.CONFIRMATION]) == 1
    assert conn.writes() == []
    assert "no-op" in capsys.readouterr().err


def test_dual_rail_reversed_pair_is_skipped(monkeypatch):
    reversed_pair = list(_DUAL_PAIR)
    reversed_pair[6], reversed_pair[7] = None, "Capitec"
    conn = _install(monkeypatch, dual, _dual_router([tuple(reversed_pair)]))
    pairs, skipped = dual.plan(conn.cursor())
    assert pairs == [] and len(skipped) == 1


# --------------------------------------------------------------------------- #
# RB-SETTLEMENT-IDENTITY-REPAIR-001
# --------------------------------------------------------------------------- #


def _meta(uetr, who):
    return json.dumps({"uetr_blob": f"ref {uetr}", "to_recipient": who})


_IDENT_ROWS = [
    (ID_K1, "ZAR", Decimal("19000000.00"), "HIST-1", _meta(UETR_A, "A1 Diamonds")),
    (ID_K2, "USD", Decimal("250000.55"), None, _meta(UETR_B, "Barclays Bank PLC")),
    (ID_O1, "ZAR", Decimal("1.00"), "HIST-3", json.dumps({"note": "no identifier"})),
]


def _ident_router(rows, clash=(), rowcount=1, latch=_ARMED):
    def route(sql, params):
        latch_result = _latch_rows(sql, latch)
        if latch_result is not None:
            return latch_result, -1
        if sql.startswith("SELECT id, currency, amount, payment_id, metadata"):
            assert "FROM fabric.settlement_transactions WHERE" in sql
            return rows, -1
        if sql.startswith("SELECT uetr FROM fabric.settlement_transactions"):
            assert "OPENJSON(?)" in sql
            assert isinstance(json.loads(params[0]), list)
            return [(u,) for u in clash], -1
        if sql.startswith("UPDATE fabric.settlement_transactions SET uetr = ?"):
            return [], rowcount
        raise AssertionError(f"unexpected statement: {sql}")

    return route


def test_identity_dry_run_is_read_only(monkeypatch):
    conn = _install(monkeypatch, ident, _ident_router(_IDENT_ROWS))
    assert ident.main([]) == 0
    assert conn.writes() == []
    _assert_tsql(conn)


def test_identity_execute_without_confirmation_refuses(monkeypatch):
    conn = _install(monkeypatch, ident, _ident_router(_IDENT_ROWS))
    assert ident.main(["--execute"]) == 1
    assert conn.writes() == [] and conn.rollbacks == 1 and conn.commits == 0


def test_identity_execute_restores_uetr_only(monkeypatch):
    conn = _install(monkeypatch, ident, _ident_router(_IDENT_ROWS))
    assert ident.main(["--execute", "--confirm", ident.CONFIRMATION]) == 0
    _assert_tsql(conn)
    writes = conn.writes()
    assert [p for _, p in writes] == [(UETR_A, ID_K1), (UETR_B, ID_K2)]
    for sql, _ in writes:
        assert sql.startswith("UPDATE fabric.settlement_transactions SET uetr = ? ")
        assert "(uetr IS NULL OR TRIM(uetr) = '')" in sql
        for column in ("amount", "status", "gl_posted", "settled_at"):
            assert not re.search(rf"\b{column}\s*=", sql)
    assert any("autonomy_latch" in s for s in conn.statements)
    assert conn.commits >= 1 and conn.rollbacks == 0


def test_identity_rowcount_drift_rolls_back(monkeypatch, capsys):
    conn = _install(monkeypatch, ident, _ident_router(_IDENT_ROWS, rowcount=0))
    assert ident.main(["--execute", "--confirm", ident.CONFIRMATION]) == 1
    assert conn.rollbacks == 1 and conn.commits == 0
    assert "rolling back" in capsys.readouterr().err


def test_identity_clash_refuses_before_any_write(monkeypatch):
    conn = _install(monkeypatch, ident, _ident_router(_IDENT_ROWS, clash=[UETR_A]))
    assert ident.main(["--execute", "--confirm", ident.CONFIRMATION]) == 1
    assert conn.writes() == [] and conn.rollbacks == 1


def test_identity_clash_check_binds_uetrs_as_json(monkeypatch):
    conn = _install(monkeypatch, ident, _ident_router(_IDENT_ROWS))
    ident.assert_identifiers_are_unique(conn.cursor(), ident.plan(conn.cursor()))
    sql, params = conn.cursor_obj.executed[-1]
    assert "uetr COLLATE Latin1_General_100_BIN2 IN" in sql
    assert json.loads(params[0]) == [UETR_A, UETR_B]


def test_identity_empty_plan_issues_valid_clash_query(monkeypatch):
    conn = _install(monkeypatch, ident, _ident_router([]))
    ident.assert_identifiers_are_unique(conn.cursor(), [])
    _, params = conn.cursor_obj.executed[-1]
    assert json.loads(params[0]) == []
    _assert_tsql(conn)


def test_identity_latch_not_armed_halts(monkeypatch, capsys):
    conn = _install(monkeypatch, ident, _ident_router(_IDENT_ROWS, latch=_ACTIVATED))
    assert ident.main(["--execute", "--confirm", ident.CONFIRMATION]) == 1
    assert conn.writes() == []
    assert "HALTED" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# RB-SETTLEMENT-SUPERSESSION-001
# --------------------------------------------------------------------------- #

_CREATED = datetime(2026, 5, 1, 9, 30, 0, 123456)
_SUP_CANDIDATES = [
    (ID_O1, "ZAR", Decimal("19000000.00"), _CREATED, _meta(UETR_A, "A1 Diamonds")),
    (ID_O2, "USD", Decimal("10.10"), _CREATED, _meta(UETR_B, "Barclays Bank PLC")),
]


def _sup_router(twins_by_uetr, existing=(), latch=_ARMED):
    def route(sql, params):
        latch_result = _latch_rows(sql, latch)
        if latch_result is not None:
            return latch_result, -1
        if sql.startswith("SELECT id, currency, amount, created_at, metadata"):
            assert "FROM fabric.settlement_transactions WHERE" in sql
            return _SUP_CANDIDATES, -1
        if sql.startswith("SELECT id, currency, amount, created_at, payment_id"):
            assert "uetr COLLATE Latin1_General_100_BIN2 = ? AND id <> ?" in sql
            return twins_by_uetr.get(params[0], []), -1
        if sql.startswith(
            "SELECT duplicate_id FROM kore_control.settlement_supersession"
        ):
            assert all(isinstance(json.loads(p), list) for p in params)
            return list(existing), -1
        if sql.startswith("INSERT INTO kore_control.settlement_supersession"):
            return [], 1
        raise AssertionError(f"unexpected statement: {sql}")

    return route


_TWINS = {
    UETR_A: [(ID_K1, "ZAR", Decimal("19000000.00"), _CREATED, "VFC-1")],
    UETR_B: [
        (ID_K2, "USD", Decimal("10.10"), _CREATED, "VFC-2"),
        (
            "55555555-5555-4555-8555-555555555555",
            "USD",
            Decimal("10.10"),
            _CREATED,
            "HIST",
        ),
    ],
}


def test_supersession_dry_run_reports_ambiguity_read_only(monkeypatch, capsys):
    conn = _install(monkeypatch, sup, _sup_router(_TWINS))
    assert sup.main([]) == 0
    assert conn.writes() == []
    _assert_tsql(conn)
    assert "REFUSED as ambiguous" in capsys.readouterr().out


def test_supersession_execute_without_confirmation_refuses(monkeypatch):
    conn = _install(monkeypatch, sup, _sup_router(_TWINS))
    assert sup.main(["--execute"]) == 1
    assert conn.writes() == [] and conn.rollbacks == 1


def test_supersession_execute_records_only_exact_pair(monkeypatch):
    conn = _install(monkeypatch, sup, _sup_router(_TWINS))
    assert sup.main(["--execute", "--confirm", sup.CONFIRMATION]) == 0
    _assert_tsql(conn)
    ((sql, params),) = conn.writes()
    assert "recorded_at_utc" in sql and "SYSUTCDATETIME()" in sql
    assert params == (
        ID_O1,
        ID_K1,
        UETR_A,
        "ZAR",
        Decimal("19000000.00"),
        sup.REASON,
        f"runbook:{sup.RUNBOOK_ID}",
    )
    assert type(params[4]) is Decimal
    assert conn.commits >= 1 and conn.rollbacks == 0


def test_supersession_restating_linkage_refuses(monkeypatch, capsys):
    conn = _install(monkeypatch, sup, _sup_router(_TWINS, existing=[(ID_O1,)]))
    assert sup.main(["--execute", "--confirm", sup.CONFIRMATION]) == 1
    assert conn.writes() == [] and conn.rollbacks == 1
    assert "re-running must not restate" in capsys.readouterr().err


def test_supersession_latch_not_armed_halts(monkeypatch):
    conn = _install(monkeypatch, sup, _sup_router(_TWINS, latch=_ACTIVATED))
    assert sup.main(["--execute", "--confirm", sup.CONFIRMATION]) == 1
    assert conn.writes() == []


def test_supersession_twin_mismatch_is_skipped(monkeypatch):
    twins = {
        UETR_A: [(ID_K1, "ZAR", Decimal("19000000.01"), _CREATED, "VFC-1")],
        UETR_B: [],
    }
    conn = _install(monkeypatch, sup, _sup_router(twins))
    pairs, skipped = sup.plan(conn.cursor())
    assert pairs == [] and len(skipped) == 2
