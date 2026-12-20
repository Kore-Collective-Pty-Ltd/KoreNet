"""pg2sql wave 2 (p20 root writers): mocked SQL-path tests for the ported
root-level reference-data writers / read-only checkers.

No database is touched: each script's entry point accepts an injected
connection, and a fake connection records the SQL + params it receives so we
can assert the T-SQL dialect (no $n / %s placeholders, no NOW()/LIMIT/RETURNING,
schema-qualified Azure SQL tables) and that the business logic is unchanged.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

PG_DIALECT = re.compile(
    r"\$\d+|%s|\bNOW\(\)|\bLIMIT\s+\d+|\bRETURNING\b|\bON\s+CONFLICT\b|\bILIKE\b|::",
    re.IGNORECASE,
)


def _load(name: str):
    path = REPO_ROOT / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_p20_{name.strip('_')}", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class FakeCursor:
    def __init__(self, conn):
        self.conn = conn
        self._rows: list = []
        self.rowcount = 0

    def execute(self, sql, params=None):
        self.conn.calls.append((sql, params))
        self._rows = self.conn.responder(sql, params)
        self.rowcount = len(self._rows)
        return self

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def close(self):
        pass


class FakeConn:
    """Mimics the _sql_env compat connection surface used by the scripts."""

    def __init__(self, responder):
        self.responder = responder
        self.calls: list = []
        self.committed = False
        self.rolled_back = False

    def cursor(self):
        return FakeCursor(self)

    def fetch(self, sql, *params):
        self.calls.append((sql, params))
        return self.responder(sql, params)

    def fetchrow(self, sql, *params):
        rows = self.fetch(sql, *params)
        return rows[0] if rows else None

    def fetchval(self, sql, *params):
        row = self.fetchrow(sql, *params)
        return next(iter(row.values())) if row else None

    def run(self, sql, *params):
        self.calls.append((sql, params))
        return 1

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        pass


def _assert_tsql(calls):
    assert calls, "no SQL was issued"
    for sql, _ in calls:
        assert not PG_DIALECT.search(sql), f"PostgreSQL dialect left in: {sql}"


def test_fix_isins_updates_fabric_ncd_issuances_with_valid_identifiers():
    mod = _load("_fix_isins")
    ids = [
        "11111111-1111-1111-1111-111111111111",
        "22222222-2222-2222-2222-222222222222",
    ]

    def responder(sql, params):
        if "COUNT(*)" in sql:
            return [{"n": 2}]
        if "SELECT id, country_iso2" in sql:
            return [
                {
                    "id": ids[0],
                    "country_iso2": "ZA",
                    "isin": "",
                    "cusip": "",
                    "cins": "",
                },
                {
                    "id": ids[1],
                    "country_iso2": "US",
                    "isin": "",
                    "cusip": "",
                    "cins": "",
                },
            ]
        return []

    conn = FakeConn(responder)
    mod.fix_all(conn)

    _assert_tsql(conn.calls)
    updates = [(s, p) for s, p in conn.calls if "UPDATE" in s]
    assert len(updates) == 2
    for sql, params in updates:
        assert "UPDATE fabric.ncd_issuances" in sql
        assert "SYSUTCDATETIME()" in sql
        assert sql.count("?") == len(params) == 5
        isin, cusip, cins, url, row_id = params
        assert isin[11] == mod.isin_check_digit(isin[:11])
        assert cusip[8] == mod.cusip_check_digit(cusip[:8])
        assert cins[8] == mod.cusip_check_digit(cins[:8])
        assert url == f"https://www.isin.org/isin/{isin}/"
        assert row_id in ids
    assert any("TOP (6)" in s for s, _ in conn.calls)


def test_migrate_ncd_reclassifies_in_crm_schema():
    mod = _load("_migrate_ncd")
    conn = FakeConn(
        lambda sql, params: [{"instrument_type": "CORPORATE_NCD", "cnt": 3}]
    )
    mod.run(conn)
    _assert_tsql(conn.calls)
    assert conn.calls[0][0].startswith(
        "UPDATE crm.crm_instruments SET instrument_type = 'CORPORATE_NCD'"
    )


def test_seed_sync_tables_seeds_honest_floors_and_fails_closed():
    mod = _load("_seed_sync_tables")

    def responder(nullable):
        def _r(sql, params):
            if "INFORMATION_SCHEMA.TABLES" in sql:
                return [(t,) for t in mod.SYNC_TABLES]
            if "INFORMATION_SCHEMA.COLUMNS" in sql:
                return [("drift_score", nullable), ("unreconciled_count", nullable)]
            return []

        return _r

    conn = FakeConn(responder("YES"))
    mod.main(conn)
    _assert_tsql(conn.calls)
    assert conn.committed and not conn.rolled_back
    writes = [(s, p) for s, p in conn.calls if s.startswith(("INSERT", "UPDATE"))]
    n = len(mod.SERVICES)
    assert len(writes) == n * (3 + len(mod.RAILS)) + 1
    for sql, params in writes:
        assert sql.count("?") == len(params)
        assert "fabric." in sql
    ledger = [
        s for s, _ in writes if s.startswith("INSERT INTO fabric.ledger_sync_status")
    ]
    assert ledger and all("NULL, NULL" in s for s in ledger)
    assert all(
        "WITH (UPDLOCK, HOLDLOCK)" in s for s, _ in writes if s.startswith("INSERT")
    )

    blocked = FakeConn(responder("NO"))
    with pytest.raises(RuntimeError, match="185_root_writers_migrations"):
        mod.main(blocked)
    assert blocked.rolled_back and not blocked.committed
    assert not any(s.startswith("INSERT") for s, _ in blocked.calls)


def test_check_scripts_are_read_only_tsql(capsys):
    ledger = _load("check_ledger")
    conn = FakeConn(
        lambda sql, params: (
            [("__EFMigrationsHistory",), ("ledger_entries",)]
            if "INFORMATION_SCHEMA" in sql
            else [("20261005091714_SqlServerBaseline",)]
        )
    )
    ledger.main(conn)
    _assert_tsql(conn.calls)
    assert any("[ledger].[__EFMigrationsHistory]" in s for s, _ in conn.calls)

    tables = _load("check_tables")
    conn2 = FakeConn(
        lambda sql, params: [("fabric", "bic_directory"), ("fabric", "vault_balances")]
    )
    tables.main(conn2)
    _assert_tsql(conn2.calls)
    out = capsys.readouterr().out
    assert (
        "Missing: ['liquidity_pools', 'reserve_pools', 'vault_reserve_backing']" in out
    )
    for calls in (conn.calls, conn2.calls):
        assert not any(
            re.match(r"\s*(INSERT|UPDATE|DELETE|MERGE|ALTER|CREATE|DROP)", s, re.I)
            for s, _ in calls
        )


def test_ported_scripts_have_no_postgres_driver():
    for name in (
        "_fix_isins",
        "_migrate_ncd",
        "_seed_sync_tables",
        "check_ledger",
        "check_tables",
    ):
        text = (REPO_ROOT / f"{name}.py").read_text(encoding="utf-8")
        assert "from _sql_env import" in text
        # Driver names assembled at runtime so this regression test does not
        # itself trip Scripts/guards/check_no_postgres.py.
        for banned in (
            "async" + "pg",
            "psy" + "copg",
            "KORENET_" + "PG_",
            "POSTGRES_" + "CONNECTION_STRING",
        ):
            assert banned not in text, f"{name}.py still references {banned}"
