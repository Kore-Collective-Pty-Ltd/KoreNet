"""Translator regression tests for KoreNetSqlDatabase._tsql/_exec.

Guards the OUTPUT-without-INTO fix: RETURNING on ON CONFLICT upserts must
not emit a bare OUTPUT clause (rejected by SQL Server on trigger-bearing
tables) — a follow-up SELECT is scheduled instead.
"""

import pytest

from korenet_infrastructure.persistence.sql_database import KoreNetSqlDatabase


@pytest.fixture()
def db():
    inst = KoreNetSqlDatabase.__new__(KoreNetSqlDatabase)
    inst._schema = "fabric"
    return inst


class FakeCursor:
    def __init__(self, rowcount=1):
        self.calls = []
        self.rowcount = rowcount

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        return self


def test_do_update_returning_uses_post_merge_select(db):
    sql, params = db._tsql(
        "INSERT INTO entity_accounts (account_id, kore_id, bank_bic, account_number, account_holder) "
        "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (bank_bic, account_number) "
        "DO UPDATE SET account_holder=EXCLUDED.account_holder RETURNING account_id",
        ("A", "K", "BIC", "ACC", "H"),
    )
    assert "OUTPUT" not in sql.upper()
    assert "MERGE fabric.entity_accounts" in sql
    assert db._pending_select == (
        "SELECT account_id FROM fabric.entity_accounts WHERE bank_bic = ? AND account_number = ?",
        ("BIC", "ACC"),
        False,
    )


def test_do_nothing_returning_is_conditional(db):
    sql, _ = db._tsql(
        "INSERT INTO vault_pairings (pairing_id, vault_id, account_id) VALUES (%s, %s, %s) "
        "ON CONFLICT (vault_id, account_id) DO NOTHING RETURNING pairing_id",
        ("P", "V", "A"),
    )
    assert "OUTPUT" not in sql.upper()
    sel, sel_params, only_if_inserted = db._pending_select
    assert sel.startswith("SELECT pairing_id FROM fabric.vault_pairings")
    assert sel_params == ("V", "A")
    assert only_if_inserted is True


def test_do_nothing_without_returning_unchanged(db):
    sql, _ = db._tsql(
        "INSERT INTO ledger_records (record_id, kore_id) VALUES (%s, %s) "
        "ON CONFLICT (record_id) DO NOTHING",
        ("R", "K"),
    )
    assert "OUTPUT" not in sql.upper()
    assert db._pending_select is None


def test_exec_runs_pending_select_after_merge(db):
    cur = FakeCursor()
    db._exec(
        cur,
        "INSERT INTO entity_accounts (account_id, bank_bic, account_number) VALUES (%s, %s, %s) "
        "ON CONFLICT (bank_bic, account_number) DO UPDATE SET bank_bic=EXCLUDED.bank_bic "
        "RETURNING account_id",
        ("A", "BIC", "ACC"),
    )
    assert len(cur.calls) == 2
    assert cur.calls[1][0].startswith("SELECT account_id")


def test_exec_do_nothing_conflict_yields_empty_result(db):
    cur = FakeCursor(rowcount=0)
    db._exec(
        cur,
        "INSERT INTO vault_pairings (pairing_id, vault_id, account_id) VALUES (%s, %s, %s) "
        "ON CONFLICT (vault_id, account_id) DO NOTHING RETURNING pairing_id",
        ("P", "V", "A"),
    )
    assert "AND 1 = 0" in cur.calls[1][0]


def test_unmappable_conflict_key_falls_back_to_output(db):
    sql, _ = db._tsql(
        "INSERT INTO t1 (a, b) VALUES (%s, %s) ON CONFLICT (z) "
        "DO UPDATE SET b=EXCLUDED.b RETURNING a",
        ("1", "2"),
    )
    assert "OUTPUT INSERTED.a" in sql
    assert db._pending_select is None


def test_plain_update_returning_passes_through(db):
    sql, _ = db._tsql("UPDATE t1 SET a=%s RETURNING a", ("1",))
    assert sql == "UPDATE t1 SET a=? RETURNING a"
    assert db._pending_select is None
