"""Azure SQL port tests for the payroll / HR / CRM document scripts (pg2sql p15).

Proves the ported scripts open their connection through ``Scripts/_sql_env.py``
(pyodbc) and issue T-SQL against the ``crm`` / ``fabric`` schemas that exist in
``db/azure-sql/010_consolidated.sql``. No database, cluster or network is
touched: ``pyodbc`` is replaced by a recording fake and AAD token lookup is
stubbed. All employee / account data below is synthetic.
"""

from __future__ import annotations

import asyncio
import csv
import importlib.util
import re
import runpy
import sys
import types
from decimal import Decimal
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "Scripts"
SCHEMA = REPO / "db" / "azure-sql" / "010_consolidated.sql"

PORTED = [
    "Scripts/_tmp_crm_emp_count.py",
    "Scripts/build_employment_contracts.py",
    "Scripts/build_onboarding_pack.py",
    "Scripts/build_payroll_eft_upload.py",
    "Scripts/build_payroll_final.py",
    "Scripts/build_sage_import.py",
    "Scripts/build_september_backpay_combined_payslips.py",
    "Scripts/extract_crm_accounts_to_registry.py",
    "Scripts/generate_all_payroll_payslips.py",
    "Scripts/generate_emp001_honest_reconciliation.py",
    "Scripts/generate_gregory_vierheilig_client_document_pack.py",
    "Scripts/rebuild_payroll_payslip_manifest.py",
    "_check_crm.py",
    "_check_crm_instruments.py",
    "_check_crm_schema.py",
    "_export_roster_pg.py",
    "_payroll_funding.py",
    "_verify_crm_cases.py",
]

# Retired-driver / PG-host tokens are assembled at runtime so this test file
# does not itself trip Scripts/guards/check_no_postgres.py.
_PG = "post" + "gres"
_PG_PORT = "54" + "32"
_PG_PATTERNS = [
    re.compile(r"\b" + "psyco" + r"pg2?\b"),
    re.compile(r"\b" + "async" + r"pg\b"),
    re.compile(_PG + r"\.database\.azure\.com"),
    re.compile(r"Host=[^;\s]*" + _PG, re.I),
    re.compile(r"port[=: ]+" + _PG_PORT + r"\b|:" + _PG_PORT, re.I),
    re.compile(r"\bILIKE\b"),
    re.compile(r"NULLS LAST"),
    re.compile(r"::text\b|::\w+\[\]"),
    re.compile(r"\bLIMIT \d"),
    re.compile(r"\bpublic\.\w"),
    re.compile(r"to_regclass|current_database\(\)"),
]


# ── recording pyodbc fake ───────────────────────────────────────────────────


class _Cursor:
    def __init__(self, conn):
        self.conn = conn
        self.description = None
        self.rowcount = -1
        self._rows: list[tuple] = []

    def execute(self, sql, *params):
        bound = params[0] if len(params) == 1 else (params or None)
        self.conn.log.append((sql, bound))
        cols, rows = self.conn.responder(sql, bound)
        self.description = [(c, None) for c in cols] if cols else None
        self._rows = list(rows)
        return self

    def fetchall(self):
        rows, self._rows = self._rows, []
        return rows

    def fetchone(self):
        return self._rows.pop(0) if self._rows else None

    def fetchmany(self, size=1):
        out, self._rows = self._rows[:size], self._rows[size:]
        return out

    def close(self):
        pass


class _Conn:
    def __init__(self, odbc, responder, log):
        self.odbc = odbc
        self.responder = responder
        self.log = log
        self.autocommit = False
        self.closed = False

    def cursor(self):
        return _Cursor(self)

    def add_output_converter(self, *_a):
        pass

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        self.closed = True


@pytest.fixture()
def fake_sql(monkeypatch):
    """Install a fake ``pyodbc`` and return a controller with ``.log``/``.set``."""
    state = types.SimpleNamespace(
        log=[], connects=[], responder=lambda s, p: (None, [])
    )

    fake = types.ModuleType("pyodbc")
    fake.Error = type("Error", (Exception,), {})
    fake.IntegrityError = type("IntegrityError", (fake.Error,), {})
    fake.ProgrammingError = type("ProgrammingError", (fake.Error,), {})
    fake.drivers = lambda: ["ODBC Driver 18 for SQL Server"]

    def _connect(odbc, timeout=None, autocommit=False, attrs_before=None):
        conn = _Conn(odbc, lambda s, p: state.responder(s, p), state.log)
        state.connects.append(conn)
        return conn

    fake.connect = _connect
    monkeypatch.setitem(sys.modules, "pyodbc", fake)
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import _sql_env

    monkeypatch.setattr(_sql_env, "_aad_access_token", lambda: "")
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING",
        "Driver={ODBC Driver 18 for SQL Server};Server=tcp:fake.invalid,1433;"
        "Database=fake;Encrypt=yes",
    )
    monkeypatch.delenv("KORENET_CRM_SQL_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("KORENET_SQL_ACCESS_TOKEN", raising=False)

    def _set(responder):
        state.responder = responder

    state.set = _set
    return state


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _assert_tsql(log):
    assert log, "no SQL was issued"
    for sql, _params in log:
        assert not re.search(r"\$\d", sql), sql  # $n placeholders translated
        assert not re.search(r"%s(?![a-z])", sql), sql  # %s translated
        for pat in _PG_PATTERNS:
            assert not pat.search(sql), (pat.pattern, sql)


# ── static checks ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("rel", PORTED)
def test_ported_script_uses_sql_env_and_no_pg_driver(rel):
    text = (REPO / rel).read_text(encoding="utf-8")
    assert "_sql_env" in text
    for pat in _PG_PATTERNS:
        assert not pat.search(text), f"{rel}: residual PG construct {pat.pattern}"


def _schema_tables() -> set[str]:
    ddl = SCHEMA.read_text(encoding="utf-8")
    return {
        f"{s}.{t}".lower()
        for s, t in re.findall(r"CREATE TABLE \[(\w+)\]\.\[(\w+)\]", ddl)
    }


@pytest.mark.parametrize("rel", PORTED)
def test_referenced_tables_exist_in_azure_sql(rel):
    tables = _schema_tables()
    text = (REPO / rel).read_text(encoding="utf-8")
    refs = {m.lower() for m in re.findall(r"\b(?:crm|fabric)\.\w+", text)}
    refs = {r for r in refs if "_" in r.split(".", 1)[1]}
    for ref in refs:
        assert ref in tables, f"{rel}: {ref} missing from {SCHEMA.name}"


# ── runtime (mocked) checks ─────────────────────────────────────────────────


def test_extract_crm_accounts_issues_tsql(fake_sql):
    mod = _load("p15_extract_crm", "Scripts/extract_crm_accounts_to_registry.py")
    cols = [
        "account_number",
        "iban",
        "currency",
        "account_bic",
        "account_type",
        "status",
        "is_primary",
        "beneficiary",
        "beneficiary_bic",
        "bank_name",
        "bank_bic",
        "bank_country",
    ]
    fake_sql.set(
        lambda s, p: (
            cols,
            [
                (
                    "000111222",
                    "",
                    "ZAR",
                    "TESTZAJJ",
                    "CURRENT",
                    "ACTIVE",
                    True,
                    "Synthetic Holder",
                    None,
                    "Synthetic Bank",
                    None,
                    "ZA",
                )
            ],
        )
    )
    out = asyncio.run(mod._extract(mod._dsn(None), "ACTIVE"))
    _assert_tsql(fake_sql.log)
    sql, params = fake_sql.log[-1]
    assert "FROM crm.crm_accounts a" in sql and "WHERE a.status = ?" in sql
    assert "CASE WHEN be.name IS NULL THEN 1 ELSE 0 END" in sql
    assert tuple(params) == ("ACTIVE",)
    assert out[0]["account"] == "000111222" and out[0]["rail"] == "OPEN_BANKING_SA"
    assert fake_sql.connects[-1].closed


@pytest.mark.parametrize(
    "rel",
    [
        "Scripts/generate_all_payroll_payslips.py",
        "Scripts/rebuild_payroll_payslip_manifest.py",
    ],
)
def test_build_profile_translates_placeholders_and_keeps_decimal(fake_sql, rel):
    mod = _load("p15_" + Path(rel).stem, rel)

    def responder(sql, params):
        if "crm.crm_payroll_employees" in sql:
            return (
                ["employee_id", "salary_usd", "status"],
                [("EMP-T01", Decimal("12345.67"), "ACTIVE")],
            )
        return (
            ["scheme_code", "value_type", "pct_salary", "effective_value_usd"],
            [
                ("S1", "PCT_SALARY", Decimal("7.50"), None),
                ("S2", "FIXED", None, Decimal("100.10")),
            ],
        )

    fake_sql.set(responder)
    import _sql_env

    conn = _sql_env.connect(mod._sql_connection_string())
    profile = asyncio.run(mod._build_profile(conn, "EMP-T01"))
    _assert_tsql(fake_sql.log)
    assert [p for _s, p in fake_sql.log] == [("EMP-T01",), ("EMP-T01",)]
    assert "crm.crm_employee_benefits" in fake_sql.log[1][0]
    assert "crm.crm_benefit_schemes" in fake_sql.log[1][0]
    pct, fixed = profile["benefits"]
    # 12345.67 * 7.50 / 100 = 925.92525 -> 925.93 (exact Decimal, ROUND_HALF_UP)
    assert pct["effective_value_usd"] == Decimal("925.93")
    assert isinstance(pct["effective_value_usd"], Decimal)
    assert fixed["effective_value_usd"] == Decimal("100.10")
    assert profile["employee"]["salary_usd"] == Decimal("12345.67")


def test_build_payroll_eft_upload_reads_crm_and_writes_exact_amounts(
    fake_sql, tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    mod = _load("p15_eft", "Scripts/build_payroll_eft_upload.py")
    fake_sql.set(
        lambda s, p: (
            ["employee_id"],
            [
                (
                    "EMP-T01",
                    "Synthetic One",
                    "000111",
                    "",
                    "fnb",
                    None,
                    None,
                    "ZAR",
                    Decimal("1234.56"),
                    "x@example.invalid",
                    "Ops",
                    "ACTIVE",
                )
            ],
        )
    )
    mod.main()
    _assert_tsql(fake_sql.log)
    assert "FROM crm.crm_payroll_employees" in fake_sql.log[0][0]
    out = tmp_path / mod.OUT_DIR / "payroll_ZAR_domestic_eft.csv"
    rows = list(csv.reader(out.open(encoding="utf-8")))
    assert rows[1][4] == "1234.56"


def test_emp001_reconciliation_joins_beneficiary_by_id(fake_sql):
    mod = _load("p15_emp001", "Scripts/generate_emp001_honest_reconciliation.py")
    emp_cols = [
        "employee_id",
        "full_name",
        "account_number",
        "bank_name",
        "swift_bic",
        "branch_code",
        "currency",
        "kyc_status",
        "sanctions_status",
        "risk_rating",
        "beneficiary_id",
    ]
    ben_cols = [
        "beneficiary_id",
        "name",
        "account_number",
        "bic",
        "bank_name",
        "branch_code",
        "screening_status",
        "status",
    ]

    def responder(sql, params):
        if "crm.crm_payroll_employees" in sql:
            return emp_cols, [
                (
                    "EMP-001",
                    "Synthetic",
                    "0",
                    "B",
                    "TESTZAJJ",
                    "1",
                    "ZAR",
                    "K",
                    "S",
                    "LOW",
                    "00000000-0000-0000-0000-000000000001",
                )
            ]
        return ben_cols, [
            ("BEN-T", "Synthetic", "0", "TESTZAJJ", "B", "1", "CLEAR", "ACTIVE")
        ]

    fake_sql.set(responder)
    emp, ben = asyncio.run(mod.load_db())
    _assert_tsql(fake_sql.log)
    assert fake_sql.log[1][0].rstrip().endswith("WHERE id=?")
    assert tuple(fake_sql.log[1][1]) == ("00000000-0000-0000-0000-000000000001",)
    assert emp["employee_id"] == "EMP-001" and ben["beneficiary_id"] == "BEN-T"


def test_emp001_reconciliation_optional_without_connection(monkeypatch):
    for var in (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "KORENET_CRM_SQL_CONNECTION_STRING",
        "SQL_SERVER",
        "ConnectionStrings__SqlConnection",
        "ConnectionStrings__FabricSqlDb",
        "ConnectionStrings__KoreNetDb",
    ):
        monkeypatch.delenv(var, raising=False)
    mod = _load("p15_emp001_none", "Scripts/generate_emp001_honest_reconciliation.py")
    assert asyncio.run(mod.load_db()) == (None, None)


def test_september_backpay_crm_details_uses_sql_env(fake_sql):
    pytest.importorskip("reportlab")
    pytest.importorskip("pypdf")
    mod = _load("p15_sept", "Scripts/build_september_backpay_combined_payslips.py")
    fake_sql.set(lambda s, p: (["employee_id"], [("EMP-T01", "Dev", "Ops", "B", "0")]))
    details = mod.crm_details()
    _assert_tsql(fake_sql.log)
    assert "FROM crm.crm_payroll_employees" in fake_sql.log[0][0]
    assert details["EMP-T01"]["position"] == "Dev"


def test_payroll_funding_renders_balances_as_exact_text(fake_sql, capsys):
    fake_sql.set(lambda s, p: (["src"], []))
    runpy.run_path(str(REPO / "_payroll_funding.py"), run_name="__main__")
    _assert_tsql(fake_sql.log)
    funding_sql = fake_sql.log[1][0]
    assert "fabric.linked_bank_accounts" in funding_sql
    assert "fabric.nostro_accounts" in funding_sql
    assert "CAST(available_balance AS NVARCHAR(64))" in funding_sql
    assert "CONVERT(NVARCHAR(64), current_balance, 3)" in funding_sql


def test_verify_crm_cases_uses_object_id(fake_sql, capsys):
    fake_sql.set(lambda s, p: (["v"], [(1,)]))
    runpy.run_path(str(REPO / "_verify_crm_cases.py"), run_name="__main__")
    _assert_tsql(fake_sql.log)
    sqls = [s for s, _ in fake_sql.log]
    assert "SELECT DB_NAME()" in sqls
    assert [p for s, p in fake_sql.log if "OBJECT_ID" in s] == [
        ("crm.crm_cases",),
        ("crm.crm_case_events",),
        ("crm.crm_contacts",),
    ]
    assert "EXISTS" in capsys.readouterr().out
