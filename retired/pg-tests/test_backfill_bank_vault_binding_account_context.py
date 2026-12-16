"""Decision-logic guards for the binding account_context backfill.

The write itself is a single UPDATE; what matters is that the script refuses to
invent or overwrite an account number, so classify() is tested directly.
"""

from __future__ import annotations

import base64
import importlib.util
import json
import pathlib
import subprocess
import sys

import pytest

MODULE_PATH = (
    pathlib.Path(__file__).resolve().parents[2]
    / "Scripts"
    / "backfill_bank_vault_binding_account_context.py"
)

spec = importlib.util.spec_from_file_location("backfill_account_context", MODULE_PATH)
assert spec and spec.loader
backfill = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = backfill
spec.loader.exec_module(backfill)


def row(**overrides):
    base = {
        "bank_id": "FNB",
        "vault_id": "FNB-ZAR-VAULT-TREASURY-627921",
        "account_context": None,
        "pairing_id": "PAIR-FNB-KC-63193789155",
        "account_number": "63193789155",
        "swift_code": "FIRNZAJJ",
        "pairing_active": True,
    }
    base.update(overrides)
    return base


def test_backfills_when_the_column_is_empty_and_the_pairing_is_sound():
    action, _ = backfill.classify(row())
    assert action == "BACKFILL"


def test_is_idempotent_once_the_value_matches():
    action, _ = backfill.classify(row(account_context="63193789155"))
    assert action == "ALREADY"


def test_refuses_to_overwrite_a_different_account():
    action, reason = backfill.classify(row(account_context="99999999999"))
    assert action == "CONFLICT"
    assert "refusing to overwrite" in reason


def test_skips_a_vault_with_no_pairing_rather_than_inventing_one():
    action, _ = backfill.classify(row(account_number=None, pairing_id=None))
    assert action == "SKIP"


def test_skips_an_inactive_pairing():
    action, _ = backfill.classify(row(pairing_active=False))
    assert action == "SKIP"


@pytest.mark.parametrize("swift", ["FIRNZAJJXXX", "SBZAZAJJ", ""])
def test_skips_when_the_pairing_belongs_to_another_bank(swift):
    action, reason = backfill.classify(row(swift_code=swift))
    assert action == "SKIP"
    assert "SWIFT" in reason


def test_an_unmapped_bank_is_not_swift_checked_but_still_backfills():
    action, _ = backfill.classify(row(bank_id="OTHER", swift_code="ANYTHING"))
    assert action == "BACKFILL"


def test_apply_requires_the_exact_confirmation_phrase(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["backfill", "--apply", "--confirm", "wrong"])
    assert backfill.main() == 2
    assert "REFUSED" in capsys.readouterr().out


# --- Azure SQL persistence layer (PostgreSQL retired) -----------------------------

BINDING_ID = "6F9619FF-8B86-D011-B42D-00C04FC964FF"
COLUMNS = [
    "binding_id",
    "bank_id",
    "vault_id",
    "account_context",
    "currency",
    "environment",
    "revoked_at",
    "pairing_id",
    "account_number",
    "swift_code",
    "pairing_active",
]


def db_row(**overrides):
    values = {
        "binding_id": BINDING_ID,
        "bank_id": "FNB",
        "vault_id": "FNB-ZAR-VAULT-TREASURY-627921",
        "account_context": None,
        "currency": "ZAR",
        "environment": "production",
        "revoked_at": None,
        "pairing_id": "PAIR-FNB-KC-63193789155",
        "account_number": "63193789155",
        "swift_code": "FIRNZAJJ",
        "pairing_active": True,
    }
    values.update(overrides)
    return tuple(values[c] for c in COLUMNS)


class FakeCursor:
    """pyodbc-shaped cursor: tuple description, tuple rows, rowcount."""

    def __init__(self, rows, update_rowcount=1, verified=None):
        self._rows = rows
        self._update_rowcount = update_rowcount
        self._verified = verified
        self.executed = []
        self.description = None
        self.rowcount = -1

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        if sql is backfill.CANDIDATES:
            self.description = [
                (c, None, None, None, None, None, True) for c in COLUMNS
            ]
        elif sql is backfill.UPDATE:
            self.rowcount = self._update_rowcount
        return self

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return (self._verified,)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeConn:
    def __init__(self, cursor):
        self._cursor = cursor
        self.commits = 0
        self.rollbacks = 0
        self.closed = False

    def cursor(self):
        return self._cursor

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def fake_db(monkeypatch):
    """Wire main() to a fake Azure SQL connection; never touches a real database."""
    state = {}

    def install(cursor):
        conn = FakeConn(cursor)

        def fake_connect(connstr, **kwargs):
            state["connstr"] = connstr
            state["kwargs"] = kwargs
            return conn

        monkeypatch.setattr(backfill, "connection_string", lambda: "Server=fake")
        monkeypatch.setattr(backfill, "to_pyodbc", lambda cs: f"ODBC[{cs}]")
        monkeypatch.setattr(backfill, "sql_connect", fake_connect)
        state["conn"] = conn
        return state

    return install


def _executed_sql(cursor):
    return [sql for sql, _ in cursor.executed]


def test_module_no_longer_depends_on_postgres():
    source = MODULE_PATH.read_text(encoding="utf-8")
    assert "psycopg" not in source
    assert "mcp-postgres-db" not in source
    assert "POSTGRES_CONNECTION_STRING" not in source


@pytest.mark.parametrize("name", ["CANDIDATES", "UPDATE", "VERIFY"])
def test_statements_are_tsql(name):
    sql = getattr(backfill, name)
    for pg_only in ("%s", "%(", '"', "public.", "::", "ILIKE", "LIMIT", "RETURNING"):
        assert pg_only not in sql, (name, pg_only)
    assert "[railsync].[bank_vault_binding]" in sql


def test_candidates_join_the_fabric_pairings_table():
    assert "LEFT JOIN [fabric].[BankAccountPairings] AS p" in backfill.CANDIDATES
    assert "p.[VaultId] = b.[vault_id]" in backfill.CANDIDATES
    assert "WHERE b.[revoked_at] IS NULL" in backfill.CANDIDATES


def test_update_keeps_its_idempotency_guards():
    sql = backfill.UPDATE
    assert sql.count("?") == 2
    assert "[account_context] IS NULL" in sql
    assert "[revoked_at] IS NULL" in sql


def test_connection_string_prefers_the_environment(monkeypatch):
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING", "Server=env;Database=KoreNetProd"
    )

    def no_kubectl(*_a, **_k):
        raise AssertionError("kubectl must not be called when the env var is set")

    monkeypatch.setattr(backfill.subprocess, "run", no_kubectl)
    assert backfill.connection_string() == "Server=env;Database=KoreNetProd"


def test_connection_string_falls_back_to_korenet_secrets(monkeypatch):
    monkeypatch.setattr(backfill, "try_sql_connection_string", lambda: "")
    seen = {}
    encoded = base64.b64encode(b"Server=secret;Database=KoreNetProd").decode()

    def fake_run(argv, **kwargs):
        seen["argv"] = argv
        return subprocess.CompletedProcess(argv, 0, stdout=encoded, stderr="")

    monkeypatch.setattr(backfill.subprocess, "run", fake_run)
    assert backfill.connection_string() == "Server=secret;Database=KoreNetProd"
    argv = seen["argv"]
    assert argv[argv.index("-n") + 1] == "default"
    assert "korenet-secrets" in argv
    assert "jsonpath={.data.sql-connection-string}" in argv


def test_connection_string_fails_closed_on_an_empty_secret(monkeypatch):
    monkeypatch.setattr(backfill, "try_sql_connection_string", lambda: "")
    monkeypatch.setattr(
        backfill.subprocess,
        "run",
        lambda argv, **_k: subprocess.CompletedProcess(argv, 0, stdout="", stderr=""),
    )
    with pytest.raises(RuntimeError, match="FAIL-CLOSED"):
        backfill.connection_string()


def test_dry_run_reads_but_never_writes(monkeypatch, capsys, fake_db):
    cursor = FakeCursor([db_row()])
    state = fake_db(cursor)
    monkeypatch.setattr(sys, "argv", ["backfill"])

    assert backfill.main() == 0

    assert state["connstr"] == "ODBC[Server=fake]"
    assert state["kwargs"] == {"database": "KoreNetProd"}
    assert _executed_sql(cursor) == [backfill.CANDIDATES]
    assert state["conn"].rollbacks == 1
    assert state["conn"].commits == 0
    assert state["conn"].closed
    lines = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
    assert lines[0]["action"] == "BACKFILL"
    assert lines[0]["bindingId"] == BINDING_ID
    assert lines[-1] == {
        "status": "DRY_RUN",
        "correlationId": lines[0]["correlationId"],
        "wouldUpdate": 1,
    }


def test_apply_updates_verifies_and_commits(monkeypatch, capsys, fake_db):
    cursor = FakeCursor(
        [db_row(), db_row(account_context="63193789155")], verified="63193789155"
    )
    state = fake_db(cursor)
    monkeypatch.setattr(
        sys, "argv", ["backfill", "--apply", "--confirm", backfill.CONFIRMATION]
    )

    assert backfill.main() == 0

    assert cursor.executed == [
        (backfill.CANDIDATES, None),
        (backfill.UPDATE, ("63193789155", BINDING_ID)),
        (backfill.VERIFY, (BINDING_ID,)),
    ]
    assert state["conn"].commits == 1
    assert state["conn"].rollbacks == 0
    assert state["conn"].closed
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["status"] == "APPLIED"


def test_apply_rolls_back_when_the_row_changed_under_us(monkeypatch, capsys, fake_db):
    cursor = FakeCursor([db_row()], update_rowcount=0)
    state = fake_db(cursor)
    monkeypatch.setattr(
        sys, "argv", ["backfill", "--apply", "--confirm", backfill.CONFIRMATION]
    )

    assert backfill.main() == 4
    assert state["conn"].rollbacks == 1
    assert state["conn"].commits == 0
    assert backfill.VERIFY not in _executed_sql(cursor)
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["status"] == "FAILED"


def test_apply_rolls_back_when_post_write_verification_fails(
    monkeypatch, capsys, fake_db
):
    cursor = FakeCursor([db_row()], verified="something-else")
    state = fake_db(cursor)
    monkeypatch.setattr(
        sys, "argv", ["backfill", "--apply", "--confirm", backfill.CONFIRMATION]
    )

    assert backfill.main() == 5
    assert state["conn"].rollbacks == 1
    assert state["conn"].commits == 0


def test_a_conflict_refuses_before_any_write(monkeypatch, capsys, fake_db):
    cursor = FakeCursor([db_row(), db_row(account_context="99999999999")])
    state = fake_db(cursor)
    monkeypatch.setattr(
        sys, "argv", ["backfill", "--apply", "--confirm", backfill.CONFIRMATION]
    )

    assert backfill.main() == 3
    assert _executed_sql(cursor) == [backfill.CANDIDATES]
    assert state["conn"].rollbacks == 1
    assert state["conn"].commits == 0
