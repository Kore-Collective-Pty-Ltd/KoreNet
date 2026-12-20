"""Mocked SQL-path tests for the pg2sql p18 (scripts-misc-generators) ports.

No database is contacted: every connection is a recording fake. The tests pin
the T-SQL shape of each ported query (placeholders, TOP, schemas, MERGE) and
the safety properties the PostgreSQL versions had (read-only scanner, owner
gate on the reconciler apply, fail-closed when migration tables are absent).
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "Scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT))

import _sql_env  # noqa: E402
import check_eg_tables  # noqa: E402
import reconcile_simulated_placeholder_hashes as recon  # noqa: E402
import scan_simulated_tranches as scan  # noqa: E402

PORTED = [
    "Scripts/activate_uganda_banks.py",
    "Scripts/apply_sync_ledger_migration.py",
    "Scripts/check_eg_tables.py",
    "Scripts/reconcile_identifier_claims.py",
    "Scripts/reconcile_simulated_placeholder_hashes.py",
    "Scripts/scan_simulated_tranches.py",
    "Scripts/settlement_replay_harness.py",
    "Scripts/rotate-migrate-korenet-secrets.ps1",
    "Scripts/setup-akv-secrets.ps1",
    "Scripts/sync_korenet_managed_service_secrets.sh",
    "generate_comprehensive_deliverables.py",
    "generate_korenow_koreiso_summary_and_citibank_topology.py",
    "generate_korenow_whitepaper.py",
]


# --------------------------------------------------------------------------- #
# Recording fakes                                                              #
# --------------------------------------------------------------------------- #
class FakeCursor:
    def __init__(self, conn):
        self.conn = conn
        self._rows: list = []
        self.description = None

    def execute(self, sql, params=None, *args):
        self.conn.executed.append((sql, params))
        rows, desc = self.conn.responder(sql, params)
        self._rows = list(rows)
        self.description = desc
        return self

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeConn:
    def __init__(self, responder=None):
        self.executed: list = []
        self.responder = responder or (lambda sql, params: ([], None))
        self.committed = False
        self.rolled_back = False
        self.closed = False
        self.readonly = None

    def cursor(self):
        return FakeCursor(self)

    def dict_cursor(self):
        return FakeCursor(self)

    def set_session(self, readonly=None, autocommit=None):
        self.readonly = readonly

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


# --------------------------------------------------------------------------- #
# Guard: no PostgreSQL reference survives in the ported files                 #
# --------------------------------------------------------------------------- #
def _guard_patterns():
    spec = importlib.util.spec_from_file_location(
        "check_no_postgres", SCRIPTS / "guards" / "check_no_postgres.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.PATTERNS


@pytest.mark.parametrize("rel", PORTED)
def test_ported_file_has_no_pg_guard_hits(rel):
    path = ROOT / rel
    if not path.exists():
        pytest.skip(f"{rel} not checked out")
    text = path.read_text(encoding="utf-8", errors="replace")
    hits = [
        (n, desc)
        for n, line in enumerate(text.splitlines(), 1)
        for pat, desc in _guard_patterns()
        if pat.search(line)
    ]
    assert hits == []


# --------------------------------------------------------------------------- #
# reconcile_simulated_placeholder_hashes                                       #
# --------------------------------------------------------------------------- #
PLACEHOLDER = "SIMULATED-PLACEHOLDER-" + "ab" * 32
COLS = [
    "uetr",
    "customer_kore_id",
    "asset",
    "recipient",
    "destination_vault",
    "minted_amount",
    "outstanding",
    "fiat_redeemed",
    "proceeds_captured",
    "minted_at",
    "settled_at",
    "status",
    "rail_ref",
    "tx_hash_mint",
    "tx_hash_settle",
    "tx_hash_redeem",
    "tx_hash_proceeds",
    "receipt_nft_token_id",
]


def _tranche_row(uetr, mint):
    from decimal import Decimal

    values = dict.fromkeys(COLS)
    values.update(
        uetr=uetr,
        minted_amount=Decimal("1000000.12345678"),
        status="SETTLED",
        tx_hash_mint=mint,
    )
    return values


def test_scan_sql_uses_tsql_top_and_dbo(monkeypatch):
    conn = FakeConn(lambda sql, p: ([_tranche_row("u-1", PLACEHOLDER)], None))
    monkeypatch.setattr(_sql_env, "connect", lambda *a, **k: conn)
    findings, err = recon.scan_sql("Server=x;Database=y", limit=7)
    assert err is None
    sql, params = conn.executed[0]
    assert "SELECT TOP (?)" in sql and "FROM dbo.payment_mirror_tranches" in sql
    assert "LIMIT" not in sql and "public." not in sql
    assert params == (7,)
    assert conn.closed
    assert [f.store for f in findings] == [recon.SQL_STORE]
    assert findings[0].recommended_action == recon.RECOMMEND_QUARANTINE
    # money stays exact (Decimal -> str, never float)
    assert findings[0].record["minted_amount"] == "1000000.12345678"


def test_scan_sql_reports_error_without_raising(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("FAIL-CLOSED: no SQL Server connection string")

    monkeypatch.setattr(_sql_env, "connect", boom)
    findings, err = recon.scan_sql("Server=x")
    assert findings == [] and err.startswith("sql scan failed")


def _finding(uetr="u'1; DROP TABLE x--"):
    cls = recon.classify_hash(PLACEHOLDER)
    return recon.RecordFinding(
        store=recon.SQL_STORE,
        locator=uetr,
        record={},
        hashes=[
            recon.HashFinding(
                "tx_hash_mint", PLACEHOLDER, cls, recon.hash_is_evidence_invalid(cls)
            )
        ],
        recommended_action=recon.RECOMMEND_QUARANTINE,
    )


def test_apply_sql_is_parameterised_single_transaction(monkeypatch):
    def responder(sql, params):
        if "OBJECT_ID" in sql:
            return [(111, 222)], None
        return [], None

    conn = FakeConn(responder)
    calls = {}

    def fake_connect(connstr, autocommit=None, **k):
        calls["autocommit"] = autocommit
        return conn

    monkeypatch.setattr(_sql_env, "connect", fake_connect)
    uetr = "u'1; DROP TABLE x--"
    res = recon.apply_sql("Server=x", [_finding(uetr)], actor="o'wner")
    assert res == {"applied": True, "records_quarantined": 1, "fields_nulled": 1}
    assert calls["autocommit"] is False and conn.committed and not conn.rolled_back
    sqls = [s for s, _ in conn.executed]
    assert "OBJECT_ID" in sqls[0]
    assert sqls[1].startswith(
        "UPDATE dbo.payment_mirror_tranches SET [tx_hash_mint] = NULL"
    )
    assert "MERGE dbo.payment_mirror_tranche_quarantine" in sqls[2]
    assert sqls[3].startswith(
        "INSERT INTO dbo.payment_mirror_tranche_reconciliation_audit"
    )
    # untrusted values only ever travel as bound parameters
    for sql, params in conn.executed[1:]:
        assert uetr not in sql and "o'wner" not in sql
        assert params[0] == uetr
    assert conn.executed[3][1] == (uetr, "tx_hash_mint", "o'wner")


def test_apply_sql_fails_closed_without_migration_tables(monkeypatch):
    conn = FakeConn(lambda sql, p: ([(None, None)], None))
    monkeypatch.setattr(_sql_env, "connect", lambda *a, **k: conn)
    with pytest.raises(RuntimeError, match="FAIL-CLOSED"):
        recon.apply_sql("Server=x", [_finding("u-1")], actor="owner")
    assert conn.rolled_back and not conn.committed
    assert len(conn.executed) == 1  # preflight only — nothing written


def test_apply_sql_refuses_non_hash_column(monkeypatch):
    f = _finding("u-1")
    f.hashes[0].field = "status"
    monkeypatch.setattr(_sql_env, "connect", lambda *a, **k: pytest.fail("no connect"))
    with pytest.raises(ValueError):
        recon.apply_sql("Server=x", [f], actor="owner")


def test_apply_gate_still_requires_confirm(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(recon, "scan_files", lambda roots, exclude=None: ([], []))
    monkeypatch.setattr(
        recon, "apply_sql", lambda *a, **k: pytest.fail("must not apply")
    )
    rc = recon.main(
        [
            "--no-db",
            "--sql-connection",
            "Server=x",
            "--apply",
            "--out",
            str(tmp_path / "r.json"),
        ]
    )
    assert rc == 2
    assert "REFUSED" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# scan_simulated_tranches                                                      #
# --------------------------------------------------------------------------- #
def test_scanner_cursor_is_select_only():
    cur = scan._ReadOnlyCursor(FakeCursor(FakeConn()))
    for stmt in (
        "UPDATE dbo.t SET a = 1",
        "DELETE FROM dbo.t",
        "SELECT 1; DROP TABLE dbo.t",
        "EXEC sp_who",
    ):
        with pytest.raises(scan.ReadOnlyViolation):
            cur.execute(stmt)
    cur.execute("SELECT 1")


def test_scanner_connect_uses_sql_env(monkeypatch):
    conn = FakeConn()
    monkeypatch.setattr(_sql_env, "connect", lambda *a, **k: conn)
    ro = scan.connect("Server=x;Database=y")
    assert isinstance(ro, scan._ReadOnlyConnection)
    assert conn.readonly is True


def test_discover_tables_uses_information_schema_in_list():
    conn = FakeConn(
        lambda sql, p: (
            [("dbo", "payment_mirror_tranches"), ("fabric", "unrelated")],
            None,
        )
    )
    cur = scan._ReadOnlyCursor(FakeCursor(conn))
    out = scan.discover_tables(cur, ["dbo", "fabric"], None)
    sql, params = conn.executed[0]
    assert "INFORMATION_SCHEMA.TABLES" in sql and "IN (?, ?)" in sql
    assert params == ("dbo", "fabric")
    assert out == [("dbo", "payment_mirror_tranches")]
    assert scan.discover_tables(cur, [], ["payment_mirror_tranches"]) == [
        ("dbo", "payment_mirror_tranches")
    ]


def test_scan_table_emits_tsql(monkeypatch):
    def responder(sql, params):
        if "INFORMATION_SCHEMA.COLUMNS" in sql and "DATA_TYPE FROM" not in sql:
            return [
                ("uetr", "nvarchar"),
                ("tx_hash_mint", "nvarchar"),
                ("status", "nvarchar"),
                ("amount", "decimal"),
            ], None
        if "TABLE_CONSTRAINTS" in sql:
            return [("uetr",)], None
        if sql.startswith("SELECT TOP (?) [uetr]"):
            return [("u-1", PLACEHOLDER, "SETTLED")], None
        return [], None

    conn = FakeConn(responder)
    cur = scan._ReadOnlyCursor(FakeCursor(conn))
    hits, note = scan.scan_table(cur, "dbo", "payment_mirror_tranches", 5)
    sql, params = conn.executed[-1]
    assert sql.startswith(
        "SELECT TOP (?) [uetr], [tx_hash_mint], [status] "
        "FROM [dbo].[payment_mirror_tranches] WHERE "
    )
    assert "LIKE ?" in sql and "ILIKE" not in sql and "::text" not in sql
    assert params[0] == 5
    assert "SELECT TOP (1)" in conn.executed[1][0]
    assert len(hits) == 1 and hits[0].promoted and hits[0].pk_hint == "u-1"


def test_scanner_identifier_quoting():
    assert scan._q("we]ird") == "[we]]ird]"


def test_scanner_resolves_sql_env_vars(monkeypatch):
    for var in scan.DSN_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "Server=x;Database=y")
    dsn, src = scan.resolve_dsn(argparse.Namespace(dsn=None, dsn_file=None))
    assert dsn == "Server=x;Database=y"
    assert src == "env KORENET_SQL_CONNECTION_STRING"


# --------------------------------------------------------------------------- #
# reconcile_identifier_claims / check_eg_tables / deliverables                 #
# --------------------------------------------------------------------------- #
def test_identifier_claims_connect_uses_sql_env(monkeypatch):
    import reconcile_identifier_claims as claims

    seen = {}
    monkeypatch.setattr(
        _sql_env, "connect", lambda *a, **k: seen.setdefault("conn", FakeConn())
    )
    assert claims._connect() is seen["conn"]
    source = Path(claims.__file__).read_text(encoding="utf-8")
    assert "FROM fabric.{table}" in source and "UPDATE fabric.{table}" in source


def test_check_eg_tables_is_read_only(monkeypatch, capsys):
    def responder(sql, params):
        if "INFORMATION_SCHEMA.TABLES" in sql:
            return [("Treaties",), ("TreatySignatures",)], None
        return [("20261031001258_ModuleFoldInWave1",)], None

    conn = FakeConn(responder)
    monkeypatch.setattr(check_eg_tables, "connect", lambda *a, **k: conn)
    assert check_eg_tables.main([]) == 0
    out = capsys.readouterr().out
    assert "Treaties" in out and "ModuleFoldInWave1" in out
    assert all(s.lstrip().upper().startswith("SELECT") for s, _ in conn.executed)
    assert conn.closed


def test_comprehensive_deliverables_reads_fabric_pairings(monkeypatch):
    pytest.importorskip("requests")
    sys.path.insert(0, str(ROOT))
    import generate_comprehensive_deliverables as gen

    row = ("ACC-1", "VAULT-1", "Investec", "IVESZAJJ", "", "SA", "signer", "PAIR-1")
    conn = FakeConn(lambda sql, p: ([row], None))
    monkeypatch.setattr(gen, "sql_connect", lambda *a, **k: conn)
    pairings = gen.get_vault_pairings()
    sql, _ = conn.executed[0]
    assert "FROM fabric.[BankAccountPairings]" in sql
    assert pairings["ACC-1"]["pairing_id"] == "PAIR-1"
    assert conn.closed


def test_korenow_summary_queries_are_tsql():
    src = (
        ROOT / "generate_korenow_koreiso_summary_and_citibank_topology.py"
    ).read_text(encoding="utf-8")
    assert "json_value(detail_json, '$.bank')" in src
    assert "from fabric.onboarding_cases" in src
    assert "fabric.[BankAccountPairings]" in src
    assert re.search(r"group by \d", src) is None
    assert (
        "->>" not in src
        and "::" not in src.split("def gather", 1)[1].split("def ", 1)[0]
    )


def test_uganda_edge_config_database_matches_committed_outputs():
    pytest.importorskip("yaml")
    if not (
        ROOT / "korenet_infrastructure" / "sovereign" / "uganda_bank_topology.py"
    ).exists():
        pytest.skip("topology module not checked out")
    import activate_uganda_banks as ug
    import yaml

    expected = {
        "host": "korenet-sql-san-prod.database.windows.net",
        "name": "KoreNetProd",
    }
    for spec in ug.UG_BANKS_28:
        assert ug.build_edge_node_config(spec)["database"] == expected
    committed = sorted(
        (ROOT / "Infrastructure" / "edge-nodes" / "configs").glob("uganda_*.yaml")
    )
    for path in committed:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(doc, dict) and "database" in doc:
            assert doc["database"] == expected, path.name
