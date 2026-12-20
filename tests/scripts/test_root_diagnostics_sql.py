"""pg2sql (root-readonly-diagnostics): mocked checks for the ported repo-root
read-only diagnostic scripts.

* A representative sample of the ported scripts is executed with
  ``_sql_env.connect`` patched to an in-memory fake (no database, no network);
  every SQL statement they issue is captured and checked for PostgreSQL-only
  dialect.
* An AST pass over every ported file asserts that no retired PostgreSQL driver
  is imported and that DB-using scripts go through ``_sql_env``. Forbidden
  module names are assembled from fragments so this file does not itself trip
  the repository PostgreSQL guard.
"""

from __future__ import annotations

import ast
import json
import re
import runpy
import sys
from decimal import Decimal
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "Scripts"

PORTED = [
    "_audit_exchange_registration.py",
    "_audit_instrument_identifiers.py",
    "_audit_instruments.py",
    "_audit_korenet_databases.py",
    "_audit_ncd.py",
    "_bond_constraints_check.py",
    "_check_bond_schema.py",
    "_check_bonds.py",
    "_check_bonds2.py",
    "_check_constraints.py",
    "_check_fabric_vaults.py",
    "_check_schema.py",
    "_check_vault_schema.py",
    "_count_postgres.py",
    "_discover_tables.py",
    "_dump_all_tables.py",
    "_fabric_schema.py",
    "_find_blackstone.py",
    "_full_db_scan.py",
    "_get_actual_data.py",
    "_ingress_audit.py",
    "_ingress_audit_probe.py",
    "_inspect3.py",
    "_inspect4.py",
    "_inspect5.py",
    "_inspect6.py",
    "_inspect7.py",
    "_inspect_beneficiaries.py",
    "_inspect_schema.py",
    "_inspect_tables2.py",
    "_inventory_treasury_vaults.py",
    "_query_master_balance.py",
    "_query_sa_vaults.py",
    "_scan_instruments.py",
    "_scan_instruments2.py",
    "_scan_other_dbs.py",
    "_schema2.py",
    "_schema_instruments.py",
    "_schema_instruments2.py",
    "_schema_instruments3.py",
    "_schema_missing.py",
    "_schema_missing2.py",
    "_verify_migration.py",
    "_verify_seed.py",
    "_vostro_check.py",
    "_vz_bene_check.py",
    "_vz_ids.py",
    "_vz_instruments.py",
    "_vz_pair_check.py",
    "_vz_zulu.py",
    "_wf_accounts.py",
    "_wf_full_list.py",
    "_wf_sovereign.py",
    "_wf_vaults_all.py",
    "_z1.py",
    "_z2.py",
]

# Offline cluster-snapshot analysers: they never opened a database connection.
NO_DB = {"_ingress_audit.py", "_ingress_audit_probe.py"}

_FORBIDDEN_MODULES = {"async" + "pg", "psy" + "copg", "psy" + "copg" + "2"}

# PostgreSQL-only dialect that must not reach Azure SQL.
_PG_DIALECT = [
    (re.compile(r"\bLIMIT\s+\d", re.I), "LIMIT n"),
    (re.compile(r"::\s*\w"), "::cast"),
    (re.compile(r"\bILIKE\b", re.I), "ILIKE"),
    (re.compile(r"\bpublic\.", re.I), "public. schema"),
    (re.compile(r"\bpg_\w+"), "pg_* catalog"),
    (re.compile(r"NULLS\s+(LAST|FIRST)", re.I), "NULLS LAST/FIRST"),
    (re.compile(r"FILTER\s*\(\s*WHERE", re.I), "FILTER (WHERE"),
    (re.compile(r"\barray_agg\b", re.I), "array_agg"),
    (re.compile(r"\bbtrim\b", re.I), "btrim"),
    (re.compile(r"information_schema\."), "lower-case information_schema"),
    (re.compile(r"\$\d"), "$n placeholder"),
    (re.compile(r"=\s*(TRUE|FALSE)\b", re.I), "boolean literal"),
]


def _dialect_violations(sql: str) -> list[str]:
    return [label for pat, label in _PG_DIALECT if pat.search(sql)]


# ---------------------------------------------------------------- fakes ---


class _Row(dict):
    """dict row with positional access (mirrors _sql_env._DictRow)."""

    def __getitem__(self, key):
        if isinstance(key, (int, slice)):
            return tuple(self.values())[key]
        return super().__getitem__(key)


class _Recorder:
    def __init__(self, responder):
        self.statements: list[tuple[str, tuple]] = []
        self._responder = responder

    def rows(self, sql: str, params: tuple) -> list:
        self.statements.append((sql, params))
        return list(self._responder(sql, params) or [])


class _FakeCursor:
    def __init__(self, rec: _Recorder):
        self._rec = rec
        self._rows: list = []
        self.description = None
        self.rowcount = -1

    def execute(self, sql, params=None, *args):
        assert not args, "unexpected extra execute() args"
        rows = self._rec.rows(sql, tuple(params) if params else ())
        if rows and isinstance(rows[0], dict):
            self.description = [(k,) for k in rows[0].keys()]
            rows = [tuple(r.values()) for r in rows]
        self._rows = rows
        return self

    def fetchall(self):
        rows, self._rows = self._rows, []
        return rows

    def fetchone(self):
        if not self._rows:
            return (0,)
        return self._rows.pop(0)

    def __iter__(self):
        return iter(self.fetchall())

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _FakeConn:
    def __init__(self, rec: _Recorder):
        self._rec = rec
        self.closed = False

    def fetch(self, sql, *params):
        return [_Row(r) for r in self._rec.rows(sql, params)]

    def fetchrow(self, sql, *params):
        rows = self.fetch(sql, *params)
        return rows[0] if rows else None

    def fetchval(self, sql, *params):
        if "DB_NAME()" in sql:
            self._rec.rows(sql, params)
            return "KoreNetProd"
        row = self.fetchrow(sql, *params)
        return next(iter(row.values())) if row else 0

    def cursor(self, *args, **kwargs):
        return _FakeCursor(self._rec)

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def run_script(monkeypatch, capsys):
    """Run a repo-root script with _sql_env.connect patched; return (stdout, recorder)."""
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import _sql_env  # noqa: PLC0415 - resolved from the prepended Scripts dir

    def _run(name: str, responder=lambda sql, params: [], argv=None):
        rec = _Recorder(responder)
        conns: list[_FakeConn] = []

        def fake_connect(*args, **kwargs):
            conn = _FakeConn(rec)
            conns.append(conn)
            return conn

        monkeypatch.setattr(_sql_env, "connect", fake_connect)
        monkeypatch.setattr(sys, "argv", [name] + list(argv or []))
        runpy.run_path(str(REPO / name), run_name="__main__")
        out = capsys.readouterr().out
        assert conns, f"{name} never called _sql_env.connect()"
        for sql, _ in rec.statements:
            bad = _dialect_violations(sql)
            assert not bad, f"{name}: PostgreSQL dialect {bad} in: {sql}"
        return out, rec

    return _run


# ---------------------------------------------------------------- tests ---


def test_package_files_exist():
    missing = [f for f in PORTED if not (REPO / f).is_file()]
    assert not missing, missing


@pytest.mark.parametrize("name", PORTED)
def test_no_postgres_driver_imports_and_sql_env_used(name):
    tree = ast.parse((REPO / name).read_text(encoding="utf-8"), filename=name)
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not (
        imported & _FORBIDDEN_MODULES
    ), f"{name} imports {imported & _FORBIDDEN_MODULES}"
    if name not in NO_DB:
        assert "_sql_env" in imported, f"{name} does not use Scripts/_sql_env.py"


@pytest.mark.parametrize("name", sorted(set(PORTED) - NO_DB))
def test_no_postgres_dialect_in_string_literals(name):
    tree = ast.parse((REPO / name).read_text(encoding="utf-8"), filename=name)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            bad = _dialect_violations(node.value)
            assert not bad, f"{name}:{node.lineno}: {bad} in {node.value[:120]!r}"


def test_audit_instruments_reads_crm_schema(run_script):
    def responder(sql, params):
        return [{"instrument_id": "I-1", "name": "Bond One", "instrument_type": "BOND"}]

    out, rec = run_script("_audit_instruments.py", responder)
    assert "Total: 1" in out
    assert "[crm].[crm_instruments]" in rec.statements[0][0]


def test_check_bonds2_uses_information_schema_and_fabric(run_script):
    def responder(sql, params):
        if "INFORMATION_SCHEMA.COLUMNS" in sql:
            return [{"column_name": "bond_id"}, {"column_name": "isin"}]
        return [{"bond_id": "B1", "isin": "XS0000000001"}]

    out, rec = run_script("_check_bonds2.py", responder)
    assert "COLS: ['bond_id', 'isin']" in out
    assert any("[fabric].[bond_records]" in s for s, _ in rec.statements)


def test_fabric_schema_parameterised_and_top(run_script):
    out, rec = run_script("_fabric_schema.py")
    cols = [(s, p) for s, p in rec.statements if "INFORMATION_SCHEMA.COLUMNS" in s]
    assert ("payments_sa", "transactions") in [p for _, p in cols]
    assert all("TOP (30)" in s and "?" in s for s, _ in cols)
    assert any(
        "SELECT TOP (2) * FROM [fabric].[Vaults]" in s for s, _ in rec.statements
    )


def test_dump_all_tables_single_pass(run_script):
    def responder(sql, params):
        if "SCHEMATA" in sql:
            return [{"schema_name": "fabric"}]
        if "INFORMATION_SCHEMA.TABLES" in sql:
            return [{"table_name": "bond_records"}]
        if "COUNT_BIG" in sql:
            return [{"": 7}]
        return []

    out, _ = run_script("_dump_all_tables.py", responder)
    assert "KoreNetProd\tfabric\tbond_records\t7" in out


def test_schema_missing_maps_public_to_db_schema(run_script):
    out, rec = run_script("_schema_missing.py")
    params = [p for s, p in rec.statements if "INFORMATION_SCHEMA.COLUMNS" in s]
    assert ("fabric", "bic_directory") in params
    assert ("payments_sa", "clearing_confirmations") in params
    assert ("genesis_audit", "genesis_audit_entries") in params


def test_check_vault_schema_aliases_aggregates(run_script):
    def responder(sql, params):
        if "SUM([Balance])" in sql:
            return [
                {
                    "sum_balance": Decimal("10.50"),
                    "min_balance": Decimal("1"),
                    "max_balance": Decimal("9.5"),
                }
            ]
        if "GROUP BY custodian" in sql:
            return [
                {"custodian": "KoreNet", "count": 2, "sum_balance": Decimal("3.25")}
            ]
        return []

    out, _ = run_script("_check_vault_schema.py", responder)
    assert "sum=10.50" in out
    assert "KoreNet: cnt=2 sum=3.25" in out
    assert "not present in the Azure SQL model" in out


def test_vz_zulu_formats_balance_exactly(run_script):
    def responder(sql, params):
        if "[crm].[crm_vaults]" in sql:
            return [
                {
                    "vault_id": "VAULT-VZ-1",
                    "name": "VZ Vault",
                    "vault_type": "X",
                    "currency": "USD",
                    "balance": Decimal("1234.50"),
                    "status": "ACTIVE",
                    "beneficiary_id": None,
                    "instrument_id": None,
                }
            ]
        return []

    out, _ = run_script("_vz_zulu.py", responder)
    assert "1,234.50" in out


def test_audit_exchange_registration_counts_and_types(run_script):
    def responder(sql, params):
        if "STRING_AGG" in sql:
            return [{"status": "ACTIVE", "n": 3, "types": "BOND|NCD"}]
        if "COUNT(*) AS total" in sql:
            keys = (
                "total linked has_isin has_cusip has_cins on_okx on_euroclear on_clearstream "
                "on_bloomberg has_contract is_tokenised globally_searchable active locked matured"
            ).split()
            return [dict.fromkeys(keys, 0) | {"total": 3}]
        return []

    out, rec = run_script("_audit_exchange_registration.py", responder)
    assert "BOND, NCD" in out
    assert "Total instruments         : 3" in out
    assert any("SUM(CASE WHEN" in s for s, _ in rec.statements)


def test_audit_instrument_identifiers_flags_invalid_isin(run_script):
    base = {
        "name": "n",
        "instrument_type": "BOND",
        "currency": "USD",
        "cusip": "037833100",
        "cins": None,
        "euroclear_isin": None,
        "clearstream_isin": None,
        "status": "ACTIVE",
        "is_globally_searchable": True,
    }

    def responder(sql, params):
        return [
            dict(base, instrument_id="OK-1", isin="US0378331005"),
            dict(base, instrument_id="BAD-1", isin="US0378331006"),
        ]

    out, rec = run_script("_audit_instrument_identifiers.py", responder)
    assert "TOTAL DEFINITE IDENTIFIER ERRORS: 1" in out
    assert "COALESCE(is_archived, 0) = 0" in rec.statements[0][0]


def test_audit_korenet_databases_walks_schemas(run_script):
    def responder(sql, params):
        if "sys.schemas" in sql:
            return [("crm",)]
        if "DB_NAME()" in sql:
            return [("KoreNetProd",)]
        if "COUNT(*) FROM INFORMATION_SCHEMA" in sql:
            return [(5,)]
        return []

    out, _ = run_script("_audit_korenet_databases.py", responder)
    row = json.loads(out.strip().splitlines()[-1])
    assert row["database"] == "KoreNetProd" and row["schema"] == "crm"
    assert row["tableCount"] == 5


def test_inventory_treasury_vaults_identity_match_param(run_script):
    def responder(sql, params):
        if "DB_NAME()" in sql:
            return [("KoreNetProd",)]
        if "sys.schemas" in sql:
            return [("fabric",)]
        if "INFORMATION_SCHEMA.TABLES" in sql:
            return [("Vaults",), ("bond_records",)]
        if "INFORMATION_SCHEMA.COLUMNS" in sql:
            return [("Id", "nvarchar"), ("Balance", "decimal")]
        if "LIKE ?" in sql:
            return [(1,)] if params == ("%bryan%",) else [(0,)]
        if "COUNT_BIG" in sql:
            return [(4,)]
        return []

    out, rec = run_script("_inventory_treasury_vaults.py", responder)
    row = json.loads(out.strip().splitlines()[-1])
    assert row["table"] == "Vaults" and row["rowCount"] == 4
    assert row["identityMatches"] == {"bryan": 1}
    assert not any("bond_records" in s for s, _ in rec.statements)


def test_z2_recovers_uetr_from_metadata(run_script):
    meta = json.dumps(
        {"uetr": "480f3760-60a4-4e78-b2f3-66ab732fecc9", "recipient": "ACME"}
    )

    def responder(sql, params):
        return [
            (1, "TT-1", "ZAR", Decimal("100.00"), meta),
            (2, "TT-2", "ZAR", Decimal("5"), None),
        ]

    out, rec = run_script("_z2.py", responder)
    assert "RECOVERABLE (uetr + recipient in metadata): 1" in out
    assert "[fabric].[settlement_transactions]" in rec.statements[0][0]


def test_verify_seed_counts_fabric_sync_tables(run_script):
    out, rec = run_script("_verify_seed.py")
    assert "uetr_sync_ledger: 0" in out
    assert all("[fabric]." in s for s, _ in rec.statements)


def test_query_master_balance_serialises_decimal(run_script):
    def responder(sql, params):
        if "crm_nostro_accounts] ORDER BY" in sql:
            return [{"nostro_ref": "N1", "balance": Decimal("1000000.01")}]
        return []

    out, _ = run_script("_query_master_balance.py", responder)
    assert '"balance": "1000000.01"' in out
