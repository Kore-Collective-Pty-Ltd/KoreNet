"""Azure SQL (T-SQL) targeting of Scripts/build_estate_audit_sql.py (epic #7978).

PostgreSQL is retired; the estate audit DDL (estate/sql/schema.sql) and audit
queries (estate/sql/audit_queries.sql) target Azure SQL (KoreNetProd), schema
``estate_audit``. These tests are static: no generated SQL is ever executed
against a database server. The dialect-neutral check SQL is exercised only on
an in-memory SQLite schema.
"""

from __future__ import annotations

import importlib
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "Scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

sqlaudit = importlib.import_module("build_estate_audit_sql")

PG_ISMS = (
    re.compile(r"\bRECURSIVE\b", re.I),
    re.compile(r"\bLIMIT\s+\d", re.I),
    re.compile(r"\bILIKE\b", re.I),
    re.compile(r"[\w)]::[a-z]", re.I),
    re.compile(r"\bNOW\s*\(", re.I),
    re.compile(r"\bsearch_path\b", re.I),
    re.compile(r"\bJSONB?\b", re.I),
    re.compile(r"\bSERIAL\b", re.I),
    re.compile(r"\bBOOLEAN\b", re.I),
    re.compile(r"\bpg_catalog\b|\bpg_[a-z]+\(", re.I),
    re.compile(r"\bpostgres", re.I),
    re.compile(r"CREATE\s+(SCHEMA|TABLE|INDEX)\s+IF\s+NOT\s+EXISTS", re.I),
)


@pytest.fixture(scope="module")
def artifacts():
    missing = [k for k, p in sqlaudit.ARTIFACTS.items() if not p.exists()]
    if missing:
        pytest.skip(f"estate input artifacts missing: {missing}")
    return {k: sqlaudit._load_json(p) for k, p in sqlaudit.ARTIFACTS.items()}


@pytest.fixture(scope="module")
def checks(artifacts):
    a = artifacts
    return sqlaudit._checks(
        a["audit"],
        a["graph"],
        a["matrix"],
        a["gaps"],
        a["omegafinal"],
        a["certs"],
        a["certgraph"],
    )


def _sqlite_columns():
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(sqlaudit.SQLITE_SCHEMA)
        tables = [
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        ]
        return {
            t: [r[1] for r in conn.execute(f"PRAGMA table_info({t})")] for t in tables
        }
    finally:
        conn.close()


def _azure_columns(ddl):
    out = {}
    for m in re.finditer(
        r"CREATE TABLE \[estate_audit\]\.\[(\w+)\] \((.*?)\n\);", ddl, re.S
    ):
        out[m.group(1)] = re.findall(r"^\s{4}\[(\w+)\] ", m.group(2), re.M)
    return out


def _derived_tables_aliased(sql):
    """Every ``FROM (`` / ``JOIN (`` derived table must carry an alias."""
    for m in re.finditer(r"\b(FROM|JOIN)\s*\(", sql):
        depth, i = 0, m.end() - 1
        while i < len(sql):
            depth += {"(": 1, ")": -1}.get(sql[i], 0)
            if depth == 0:
                break
            i += 1
        tail = sql[i + 1 :].lstrip()
        if not re.match(r"(AS\s+)?[A-Za-z_]\w*", tail) or re.match(
            r"(WHERE|GROUP|ORDER|HAVING|UNION|ON)\b", tail, re.I
        ):
            return False
    return True


# ---------------------------------------------------------------------------
# DDL (estate/sql/schema.sql)
# ---------------------------------------------------------------------------


def test_azure_schema_matches_sqlite_tables_and_columns():
    assert _azure_columns(sqlaudit.AZURE_SQL_SCHEMA) == _sqlite_columns()


def test_audit_tables_constant_covers_every_table():
    assert set(sqlaudit.AUDIT_TABLES) == set(_sqlite_columns())


def test_azure_schema_is_tsql_not_postgres():
    ddl = sqlaudit.azure_sql_schema()
    for pat in PG_ISMS:
        assert not pat.search(ddl), pat.pattern
    # deprecated LOB TEXT type must not be used for any column
    assert not re.search(r"^\s{4}\[\w+\] text\b", ddl, re.M | re.I)
    assert "IF SCHEMA_ID(N'estate_audit') IS NULL" in ddl
    for table in sqlaudit.AUDIT_TABLES:
        assert f"IF OBJECT_ID(N'estate_audit.{table}', N'U') IS NULL" in ddl


def test_azure_schema_emits_every_sqlite_index():
    ddl = sqlaudit.azure_sql_schema()
    sqlite_idx = set(re.findall(r"CREATE INDEX (\w+) ON", sqlaudit.SQLITE_INDEXES))
    assert {i for i, _, _ in sqlaudit.AZURE_SQL_INDEXES} == sqlite_idx
    for idx, table, col in sqlaudit.AZURE_SQL_INDEXES:
        assert f"CREATE INDEX [{idx}] ON [estate_audit].[{table}] ([{col}]);" in ddl


def test_azure_schema_wide_integers_are_bigint():
    # measured: size_bytes and mock-form seeds exceed INT range
    ddl = sqlaudit.AZURE_SQL_SCHEMA
    assert "[size_bytes] bigint NULL" in ddl
    assert "[seed] bigint NULL" in ddl


def test_azure_schema_keys_fit_index_key_limit():
    """PK / index keys stay within SQL Server's 900-byte clustered limit."""
    ddl = sqlaudit.AZURE_SQL_SCHEMA
    for m in re.finditer(
        r"CREATE TABLE \[estate_audit\]\.\[(\w+)\] \((.*?)\n\);", ddl, re.S
    ):
        widths = {
            c: (int(n) * 2 if n.isdigit() else 10**9)
            for c, n in re.findall(
                r"^\s{4}\[(\w+)\] nvarchar\((\w+)\)", m.group(2), re.M
            )
        }
        pk = re.search(r"PRIMARY KEY \(([^)]*)\)", m.group(2))
        if pk:
            cols = re.findall(r"\[(\w+)\]", pk.group(1))
            assert sum(widths.get(c, 8) for c in cols) <= 900, m.group(1)


def test_checked_in_schema_sql_is_current():
    assert (ROOT / "estate" / "sql" / "schema.sql").read_text(
        encoding="utf-8"
    ) == sqlaudit.azure_sql_schema()


# ---------------------------------------------------------------------------
# Audit queries (estate/sql/audit_queries.sql)
# ---------------------------------------------------------------------------


def test_check_sql_is_shared_sqlite_tsql_subset(checks):
    for cid, _metric, sql, _exp, _cmp in checks:
        for pat in PG_ISMS:
            assert not pat.search(sql), (cid, pat.pattern)
        assert _derived_tables_aliased(sql), cid
        assert not re.search(r"GROUP BY b\b", sql), cid


def test_check_sql_runs_on_empty_sqlite_schema(checks):
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(sqlaudit.SQLITE_SCHEMA)
        conn.executescript(sqlaudit.SQLITE_INDEXES)
        for cid, _metric, sql, _exp, _cmp in checks:
            assert conn.execute(sql).fetchone() is not None, cid
    finally:
        conn.close()


def test_qualify_for_azure_sql_prefixes_every_relation(checks):
    tables = "|".join(sqlaudit.AUDIT_TABLES)
    for cid, _metric, sql, _exp, _cmp in checks:
        q = sqlaudit.qualify_for_azure_sql(sql)
        refs = re.findall(r"\b(?:FROM|JOIN)\s+([\w.]+)", q)
        for ref in refs:
            assert ref == "walk" or ref.startswith("estate_audit."), (cid, ref)
        assert not re.search(rf"\b(?:FROM|JOIN)\s+({tables})\b", q), cid
        assert "estate_audit.estate_audit." not in q


def test_qualify_does_not_touch_columns():
    sql = "SELECT COUNT(*) FROM estate_matrix WHERE audit=1 AND exam=0"
    assert (
        sqlaudit.qualify_for_azure_sql(sql)
        == "SELECT COUNT(*) FROM estate_audit.estate_matrix WHERE audit=1 AND exam=0"
    )


def test_emit_queries_sql_targets_azure_sql(tmp_path, checks):
    rows = [
        {
            "check_id": cid,
            "metric": metric,
            "sql": sql,
            "expected": 1,
            "observed": 1,
            "status": "PASS",
        }
        for cid, metric, sql, _e, _c in checks
    ]
    out = tmp_path / "audit_queries.sql"
    sqlaudit.emit_queries_sql(rows, out)
    text = out.read_text(encoding="utf-8")
    assert "Azure SQL (KoreNetProd)" in text
    stmts = [ln for ln in text.splitlines() if ln and not ln.startswith("--")]
    for pat in PG_ISMS:
        assert not any(pat.search(s) for s in stmts), pat.pattern
    assert stmts[0] == "SET NOCOUNT ON;"
    assert len(stmts) == len(rows) + 1
    assert all(s.endswith(";") for s in stmts)


def test_checked_in_audit_queries_sql_is_current(checks):
    text = (ROOT / "estate" / "sql" / "audit_queries.sql").read_text(encoding="utf-8")
    stmts = [
        ln
        for ln in text.splitlines()
        if ln and not ln.startswith("--") and ln != "SET NOCOUNT ON;"
    ]
    expected = [
        sqlaudit.qualify_for_azure_sql(sql.rstrip(";")) + ";"
        for _cid, _m, sql, _e, _c in checks
    ]
    assert stmts == expected


def test_tsql_parses_with_sqlglot(checks):
    sqlglot = pytest.importorskip("sqlglot")
    for cid, _metric, sql, _exp, _cmp in checks:
        q = sqlaudit.qualify_for_azure_sql(sql)
        parsed = sqlglot.parse_one(q, read="tsql")
        assert parsed is not None, cid


# ---------------------------------------------------------------------------
# --azure-sql readiness (never connects) and --sql-artifacts-only
# ---------------------------------------------------------------------------

_CONN_VARS = (
    "KORENET_SQL_CONNECTION_STRING",
    "SQL_CONNECTION_STRING",
    "ConnectionStrings__SqlConnection",
    "ConnectionStrings__FabricSqlDb",
    "ConnectionStrings__KoreNetDb",
    "SQL_SERVER",
    "SQL_DATABASE",
)


def test_azure_sql_load_skipped_without_connection_string(monkeypatch):
    for v in _CONN_VARS:
        monkeypatch.delenv(v, raising=False)
    r = sqlaudit.try_azure_sql_load()
    assert r["status"] == "skipped"
    assert "KORENET_SQL_CONNECTION_STRING" in r["reason"]


def test_azure_sql_load_prepared_never_leaks_connection_string(monkeypatch):
    secret = "Server=tcp:x.database.windows.net;Database=KoreNetProd;Password=s3cr3t"
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", secret)
    r = sqlaudit.try_azure_sql_load()
    assert r["status"] == "prepared"
    assert r["schema"] == "estate_audit"
    blob = json.dumps(r)
    assert "s3cr3t" not in blob and "database.windows.net" not in blob


def test_cli_rejects_retired_postgres_flag():
    with pytest.raises(SystemExit):
        sqlaudit.main(["--postgres-dsn", "x"])


def test_sql_artifacts_only_does_not_rebuild_db(tmp_path, monkeypatch, artifacts):
    snap = {
        "generated": "snapshot-ts",
        "checks": [
            {
                "check_id": "load.modules",
                "expected": 7,
                "observed": 7,
                "status": "PASS",
            }
        ],
    }
    snap_path = tmp_path / "audit_sql.json"
    snap_path.write_text(json.dumps(snap), encoding="utf-8")
    monkeypatch.setattr(sqlaudit, "AUDIT_JSON_OUT", snap_path)
    monkeypatch.setattr(sqlaudit, "SCHEMA_SQL_OUT", tmp_path / "schema.sql")
    monkeypatch.setattr(sqlaudit, "QUERIES_SQL_OUT", tmp_path / "audit_queries.sql")
    monkeypatch.setattr(sqlaudit, "SQL_DIR", tmp_path)
    monkeypatch.setattr(sqlaudit, "REPO_ROOT", tmp_path)

    def _boom(*_a, **_k):
        raise AssertionError("build_db must not run in --sql-artifacts-only")

    monkeypatch.setattr(sqlaudit, "build_db", _boom)
    monkeypatch.setattr(sqlaudit, "run_audit", _boom)
    assert sqlaudit.main(["--sql-artifacts-only"]) == 0
    assert (tmp_path / "schema.sql").read_text(
        encoding="utf-8"
    ) == sqlaudit.azure_sql_schema()
    q = (tmp_path / "audit_queries.sql").read_text(encoding="utf-8")
    assert "-- load.modules :: modules loaded (expected=7, observed=7, PASS)" in q
    assert "NOT_IN_SNAPSHOT" in q
    assert os.path.exists(snap_path)
