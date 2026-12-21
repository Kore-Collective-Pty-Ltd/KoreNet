"""Static/unit tests for Scripts/verify_bank_rail_guards.py (Azure SQL port).

Never touches a database: connect() is replaced with an in-memory fake that
raises pyodbc-shaped errors carrying SQL Server native error numbers.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from Scripts.guards.check_no_postgres import FORBIDDEN_PYTHON_DRIVER

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "Scripts" / "verify_bank_rail_guards.py"


def _load():
    spec = importlib.util.spec_from_file_location("verify_bank_rail_guards", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def mod():
    return _load()


class FakeOdbcError(Exception):
    """Mimics pyodbc.Error: args = (sqlstate, message)."""


def _odbc(sqlstate: str, text: str, native: int, terminated: bool = True):
    msg = (
        "[Microsoft][ODBC Driver 18 for SQL Server][SQL Server]"
        f"{text} ({native}) (SQLExecDirectW)"
    )
    if terminated:
        msg += (
            f"; [{sqlstate}] [Microsoft][ODBC Driver 18 for SQL Server]"
            "[SQL Server]The statement has been terminated. (3621)"
        )
    return FakeOdbcError(sqlstate, msg)


UNIQUE = _odbc(
    "23000",
    "Violation of UNIQUE KEY constraint 'bank_shadow_ledger_idempotency_key_key'. "
    "Cannot insert duplicate key in object 'railsync.bank_shadow_ledger'.",
    2627,
)
UNIQUE_INDEX = _odbc(
    "23000",
    "Cannot insert duplicate key row in object 'railsync.bank_ledger_sync' with "
    "unique index 'bank_ledger_sync_single_posting_uq'.",
    2601,
)
CHECK_VERDICT = _odbc(
    "23000",
    "The INSERT statement conflicted with the CHECK constraint "
    '"bank_reconciliation_verdict_chk".',
    547,
)
CHECK_PERM = _odbc(
    "23000",
    "The INSERT statement conflicted with the CHECK constraint "
    '"bank_vault_binding_perm_chk".',
    547,
)
FK = _odbc(
    "23000",
    "The INSERT statement conflicted with the FOREIGN KEY constraint "
    '"bank_vault_binding_node_id_fkey".',
    547,
)
NOT_NULL = _odbc(
    "23000",
    "Cannot insert the value NULL into column 'evaluated_at', table "
    "'KoreNetProd.railsync.bank_reconciliation'; column does not allow nulls.",
    515,
)
NO_DELETE = _odbc(
    "42000",
    "railsync.bank_shadow_ledger is append-only; DELETE rejected on shadow_id x",
    51001,
    terminated=False,
)
IMMUTABLE = _odbc(
    "42000",
    "railsync.bank_shadow_ledger observation columns are immutable (shadow_id x)",
    51002,
    terminated=False,
)


# ----------------------------------------------------------------- classify


def test_unique_classification(mod):
    assert mod.is_unique_violation(UNIQUE)
    assert mod.is_unique_violation(UNIQUE_INDEX)
    for other in (CHECK_VERDICT, FK, NOT_NULL, NO_DELETE):
        assert not mod.is_unique_violation(other)


def test_check_classification_excludes_fk_and_not_null(mod):
    assert mod.is_check_violation(CHECK_VERDICT)
    assert mod.is_check_violation(CHECK_PERM)
    assert not mod.is_check_violation(FK)  # same 547, different meaning
    assert not mod.is_check_violation(NOT_NULL)
    assert not mod.is_check_violation(UNIQUE)


def test_append_only_classification(mod):
    assert mod.is_append_only_raise(NO_DELETE)
    assert mod.is_append_only_raise(IMMUTABLE)
    assert not mod.is_append_only_raise(_odbc("42000", "user raise", 50000))
    assert not mod.is_append_only_raise(CHECK_VERDICT)


def test_native_errors_collects_all_numbers(mod):
    assert mod.native_errors(UNIQUE) == {2627, 3621}
    assert mod.native_errors(FakeOdbcError("no number here")) == set()


def test_first_line_strips_driver_prefix(mod):
    assert mod.first_line(NO_DELETE).startswith(
        "railsync.bank_shadow_ledger is append-only"
    )
    assert len(mod.first_line(NO_DELETE)) <= 80


def test_source_is_tsql_without_postgres(mod):
    text = SCRIPT.read_text(encoding="utf-8")
    for token in (
        FORBIDDEN_PYTHON_DRIVER,
        "mcp-postgres-db",
        "POSTGRES_CONNECTION_STRING",
        "::jsonb",
        "ARRAY[",
        "repeat(",
        "now()",
        "SAVEPOINT",
        "%s",
    ):
        assert token not in text, token
    assert "REPLICATE(N'a',64)" in mod.INSERT
    assert "SYSUTCDATETIME()" in mod.INSERT
    assert mod.INSERT.count("?") == 3


# -------------------------------------------------------------------- fake db


class FakeDb:
    """Simulates railsync.bank_* with or without the guards."""

    def __init__(self, guarded=True, recon_error=None):
        self.guarded = guarded
        self.recon_error = recon_error
        self.rollbacks = 0
        self.closed = 0
        self.statements: list = []
        self.committed_shadow_rows = 0
        self._reset()

    def _reset(self):
        self.keys: set[str] = set()
        self.posted: set[str] = set()

    def rollback(self):
        self.rollbacks += 1
        self._reset()

    def execute(self, sql, params):
        self.statements.append((sql, params))
        s = " ".join(sql.split())
        if s.startswith("INSERT INTO railsync.bank_shadow_ledger"):
            key = params[1]
            if self.guarded and key in self.keys:
                raise UNIQUE
            self.keys.add(key)
            return []
        if s.startswith("DELETE FROM railsync.bank_shadow_ledger"):
            if self.guarded:
                self._reset()  # trigger error dooms the transaction
                raise NO_DELETE
            return []
        if s.startswith("UPDATE railsync.bank_shadow_ledger SET amount"):
            if self.guarded:
                self._reset()
                raise IMMUTABLE
            return []
        if s.startswith("UPDATE railsync.bank_shadow_ledger SET ledger_state"):
            return []
        if s.startswith("INSERT INTO railsync.bank_ledger_sync"):
            if self.guarded and params[2] in self.posted:
                raise UNIQUE_INDEX
            self.posted.add(params[2])
            return []
        if s.startswith("INSERT INTO railsync.bank_reconciliation"):
            if self.recon_error is not None:
                raise self.recon_error
            if self.guarded:
                raise CHECK_VERDICT
            return []
        if s.startswith("INSERT INTO railsync.bank_agent_node"):
            return []
        if s.startswith("INSERT INTO railsync.bank_vault_binding"):
            if self.guarded:
                raise CHECK_PERM
            return []
        if s.startswith("SELECT COUNT(*) FROM railsync.bank_shadow_ledger"):
            return [(self.committed_shadow_rows,)]
        if s.startswith("SELECT COUNT(*) FROM railsync.bank_agent_node"):
            return [(0,)]
        raise AssertionError(f"unexpected SQL: {s[:80]}")


class FakeCursor:
    def __init__(self, db):
        self.db = db
        self._rows: list = []

    def execute(self, sql, params=None):
        self._rows = self.db.execute(sql, params)
        return self

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeConn:
    def __init__(self, db):
        self.db = db

    def cursor(self):
        return FakeCursor(self.db)

    def rollback(self):
        self.db.rollback()

    def commit(self):
        pass

    def close(self):
        self.db.closed += 1

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _wire(monkeypatch, mod, db):
    calls = []

    def fake_connect(connstr, autocommit=False, database=None, **_):
        calls.append((autocommit, database))
        return FakeConn(db)

    monkeypatch.setattr(mod, "_sql_connect", fake_connect)
    monkeypatch.setattr(mod, "connection_string", lambda: "Server=fake;Database=x")
    return calls


# ----------------------------------------------------------------------- main


def test_all_guards_enforce(monkeypatch, capsys, mod):
    db = FakeDb(guarded=True)
    calls = _wire(monkeypatch, mod, db)
    assert mod.main() == 0
    out = capsys.readouterr().out
    assert "ALL GUARDS ENFORCE" in out
    assert '"duplicateIdempotencyKey": "rejected (unique constraint)"' in out
    assert '"doublePosting": "rejected (single-posting unique index)"' in out
    assert '"forcedVerdict": "rejected (verdict check constraint)"' in out
    assert '"overbroadPermission": "rejected (permission check constraint)"' in out
    assert '"advanceLedgerState": "allowed (derived projection)"' in out
    assert '"delete": "rejected (railsync.bank_shadow_ledger is append-only' in out
    assert '"mutateAmount": "rejected (railsync.bank_shadow_ledger observation' in out
    # Every probe connection is transactional and pinned to KoreNetProd.
    assert calls and all(c == (False, "KoreNetProd") for c in calls)
    assert db.closed == 1
    # Each of the 8 seeded transactions plus the final safety net rolled back.
    assert db.rollbacks >= 9
    for sql, _ in db.statements:
        assert "%s" not in sql


def test_unguarded_schema_fails(monkeypatch, capsys, mod):
    db = FakeDb(guarded=False)
    _wire(monkeypatch, mod, db)
    assert mod.main() == 1
    out = capsys.readouterr().out
    assert "FAILED GUARDS" in out
    for guard in (
        "duplicateIdempotencyKey",
        "delete",
        "mutateAmount",
        "doublePosting",
        "forcedVerdict",
        "overbroadPermission",
    ):
        assert guard in out.split("FAILED GUARDS")[1]


@pytest.mark.parametrize("error", [NOT_NULL, FK])
def test_unrelated_integrity_error_is_not_counted_as_guard(
    monkeypatch, capsys, mod, error
):
    db = FakeDb(guarded=True, recon_error=error)
    _wire(monkeypatch, mod, db)
    with pytest.raises(FakeOdbcError):
        mod.main()
    assert "ALL GUARDS ENFORCE" not in capsys.readouterr().out
    assert db.closed == 1  # finally: rollback + close still ran
