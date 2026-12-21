"""Azure SQL persistence tests for the KoreBank register generators.

Covers Scripts/generate_korebank_activation_register.py,
Scripts/generate_korebank_employee_welcome_packs.py and
Scripts/generate_korebank_kyc_register.py. No live database is touched: the
pyodbc connection and the kubectl secret fallback are replaced with fakes.
All employee data below is synthetic.
"""

from __future__ import annotations

import base64
import csv
import importlib.util
import json
import re
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from Scripts.guards.check_no_postgres import FORBIDDEN_PYTHON_DRIVER

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "Scripts"
SCHEMA = REPO_ROOT / "db" / "azure-sql" / "010_consolidated.sql"

pytest.importorskip("reportlab")


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


activation = _load(
    "korebank_activation_sql", "generate_korebank_activation_register.py"
)
welcome = _load("korebank_welcome_sql", "generate_korebank_employee_welcome_packs.py")
kyc = _load("korebank_kyc_sql", "generate_korebank_kyc_register.py")

MODULES = [activation, welcome, kyc]
MODULE_IDS = ["activation", "welcome", "kyc"]


# ── fakes ───────────────────────────────────────────────────────────────────


class FakeCursor:
    def __init__(self, conn: "FakeConn") -> None:
        self.conn = conn
        self.description = None
        self._rows: list[tuple] = []

    def execute(self, sql, params=None):
        self.conn.executed.append((sql, params))
        if self.conn.fail_on_execute:
            raise RuntimeError("simulated driver failure")
        self.description = [
            (name, None, None, None, None, None, True) for name in self.conn.columns
        ]
        self._rows = list(self.conn.rows)
        return self

    def fetchall(self):
        return self._rows

    def close(self):
        self.conn.cursor_closed = True


class FakeConn:
    def __init__(self, columns, rows, fail_on_execute=False) -> None:
        self.columns = list(columns)
        self.rows = list(rows)
        self.fail_on_execute = fail_on_execute
        self.executed: list[tuple] = []
        self.commits = 0
        self.rollbacks = 0
        self.closed = False
        self.cursor_closed = False

    def cursor(self):
        return FakeCursor(self)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True


def _install(
    monkeypatch, module, conn: FakeConn, connstr="Server=tcp:fake;Database=KoreNetProd"
):
    captured: dict = {}

    def fake_connect(connstr_arg=None, **kwargs):
        captured["connstr"] = connstr_arg
        captured.update(kwargs)
        return conn

    monkeypatch.setattr(module, "sql_connect", fake_connect)
    monkeypatch.setattr(module, "try_sql_connection_string", lambda *a, **k: connstr)
    return captured


ACTIVATION_COLUMNS = [
    "employee_id",
    "full_name",
    "email",
    "status",
    "salary_usd",
    "kyc_status",
    "sanctions_status",
    "pep_status",
    "account_number",
    "beneficial_holder",
    "payslip_generated_at",
]
WELCOME_COLUMNS = [
    "employee_id",
    "full_name",
    "email",
    "status",
    "currency",
    "account_number",
    "kyc_status",
    "start_date",
]
KYC_COLUMNS = [
    "employee_id",
    "full_name",
    "email",
    "status",
    "kyc_status",
    "sanctions_status",
    "pep_status",
    "risk_rating",
    "screened_at",
    "screened_by",
    "has_residential_address",
    "kore_id",
]


# ── dialect + schema ────────────────────────────────────────────────────────


def _table_columns() -> set[str]:
    ddl = SCHEMA.read_text(encoding="utf-8")
    match = re.search(
        r"CREATE TABLE \[crm\]\.\[crm_payroll_employees\] \((.*?)\n\);", ddl, re.S
    )
    assert match, "crm.crm_payroll_employees DDL not found in db/azure-sql"
    return set(re.findall(r"^\s*\[(\w+)\]", match.group(1), re.M))


@pytest.mark.parametrize("module", MODULES, ids=MODULE_IDS)
def test_query_is_tsql_against_the_azure_sql_table(module) -> None:
    sql = module.EMPLOYEE_QUERY
    assert "[crm].[crm_payroll_employees]" in sql
    for pg_only in ("btrim", "ILIKE", "::", "%s", "public.", "NOW()", "LIMIT "):
        assert pg_only not in sql, pg_only
    for forbidden in ("INSERT", "UPDATE ", "DELETE", "DROP", "ALTER", "MERGE", "EXEC"):
        assert forbidden not in sql.upper(), forbidden


@pytest.mark.parametrize("module", MODULES, ids=MODULE_IDS)
def test_every_referenced_column_exists_in_the_azure_sql_schema(module) -> None:
    columns = _table_columns()
    select_list = module.EMPLOYEE_QUERY.split("FROM")[0]
    # Lowercase identifiers are column references; T-SQL keywords and
    # functions are uppercase. Exclude the bit type name and computed alias.
    referenced = set(re.findall(r"\b([a-z_]+)\b", select_list)) - {
        "bit",
        "has_residential_address",
    }
    assert referenced, "no columns parsed"
    assert referenced <= columns, referenced - columns


def test_status_match_stays_case_sensitive_like_postgres() -> None:
    assert "COLLATE Latin1_General_100_BIN2 = N'ACTIVE'" in welcome.EMPLOYEE_QUERY


@pytest.mark.parametrize("module", MODULES, ids=MODULE_IDS)
def test_no_postgres_driver_or_secret_remains(module) -> None:
    source = Path(module.__file__).read_text(encoding="utf-8")
    for needle in (
        FORBIDDEN_PYTHON_DRIVER,
        "mcp-postgres-db",
        "POSTGRES_CONNECTION_STRING",
        "KORENET_PG_CONNECTION_STRING",
        "KORENET_CRM_PG_CONNECTION_STRING",
        "CRM_DATABASE_URL",
        "korenet-copilot",
    ):
        assert needle not in source, needle


# ── connection resolution ───────────────────────────────────────────────────


@pytest.mark.parametrize("module", MODULES, ids=MODULE_IDS)
def test_env_connection_string_wins_and_kubectl_is_not_called(
    monkeypatch, module
) -> None:
    monkeypatch.setattr(
        module,
        "try_sql_connection_string",
        lambda *a, **k: "Server=env;Database=KoreNetProd",
    )

    def boom(*_a, **_k):
        raise AssertionError("kubectl must not be called when env resolves")

    monkeypatch.setattr(module.subprocess, "run", boom)
    assert module.connection_string() == "Server=env;Database=KoreNetProd"


@pytest.mark.parametrize("module", MODULES, ids=MODULE_IDS)
def test_kubectl_fallback_reads_korenet_secrets_sql_key(monkeypatch, module) -> None:
    for var in (
        "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "ConnectionStrings__SqlConnection",
        "ConnectionStrings__FabricSqlDb",
        "ConnectionStrings__KoreNetDb",
        "SQL_SERVER",
        "SQL_DATABASE",
    ):
        monkeypatch.delenv(var, raising=False)
    # A legacy Postgres variable must never be honoured.
    monkeypatch.setenv(
        "KORENET_PG_CONNECTION_STRING", "postgresql://legacy/korenet_crm"
    )
    calls: list[list[str]] = []

    class Result:
        stdout = base64.b64encode(b"Server=tcp:kube;Database=KoreNetProd")

    def fake_run(argv, **kwargs):
        calls.append(argv)
        assert kwargs.get("check") is True
        return Result()

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    resolved = module.connection_string()

    assert resolved == "Server=tcp:kube;Database=KoreNetProd"
    argv = calls[0]
    assert argv[argv.index("-n") + 1] == "default"
    assert "korenet-secrets" in argv
    assert "jsonpath={.data.sql-connection-string}" in argv


@pytest.mark.parametrize("module", MODULES, ids=MODULE_IDS)
def test_empty_secret_fails_closed(monkeypatch, module) -> None:
    monkeypatch.setattr(module, "try_sql_connection_string", lambda *a, **k: "")

    class Result:
        stdout = b""

    monkeypatch.setattr(module.subprocess, "run", lambda *a, **k: Result())
    with pytest.raises(RuntimeError, match="FAIL-CLOSED"):
        module.connection_string()


# ── read-only fetch ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "module,columns,params",
    [
        (activation, ACTIVATION_COLUMNS, ("%@korenet.cloud",)),
        (welcome, WELCOME_COLUMNS, None),
        (kyc, KYC_COLUMNS, ("%@korenet.cloud",)),
    ],
    ids=MODULE_IDS,
)
def test_fetch_is_single_select_rolled_back_never_committed(
    monkeypatch, module, columns, params
) -> None:
    conn = FakeConn(columns, [tuple(f"v{i}" for i in range(len(columns)))])
    captured = _install(monkeypatch, module, conn)

    rows = module.fetch_employees()

    assert len(conn.executed) == 1
    sql, sent = conn.executed[0]
    assert sql == module.EMPLOYEE_QUERY
    assert sent == params
    assert conn.commits == 0 and conn.rollbacks == 1
    assert conn.closed and conn.cursor_closed
    assert captured["connstr"] == "Server=tcp:fake;Database=KoreNetProd"
    assert captured.get("database") is None
    assert rows == [dict(zip(columns, (f"v{i}" for i in range(len(columns)))))]


@pytest.mark.parametrize("module", MODULES, ids=MODULE_IDS)
def test_database_override_is_passed_to_connect(monkeypatch, module) -> None:
    conn = FakeConn(["employee_id"], [])
    captured = _install(monkeypatch, module, conn)

    module.fetch_employees("KoreNetProd")

    assert captured["database"] == "KoreNetProd"


@pytest.mark.parametrize("module", MODULES, ids=MODULE_IDS)
def test_failed_read_still_rolls_back_and_closes(monkeypatch, module) -> None:
    conn = FakeConn(["employee_id"], [], fail_on_execute=True)
    _install(monkeypatch, module, conn)

    with pytest.raises(RuntimeError, match="simulated"):
        module.fetch_employees()

    assert conn.commits == 0 and conn.rollbacks == 1 and conn.closed


@pytest.mark.parametrize("module", [activation, kyc], ids=["activation", "kyc"])
def test_naive_datetime2_values_are_returned_as_utc(monkeypatch, module) -> None:
    naive = datetime(2026, 9, 25, 8, 30, 0, 123456)
    conn = FakeConn(["employee_id", "screened_at"], [("EMP-1", naive)])
    _install(monkeypatch, module, conn)

    row = module.fetch_employees()[0]

    assert row["screened_at"] == naive.replace(tzinfo=timezone.utc)
    assert str(row["screened_at"]) == "2026-09-25 08:30:00.123456+00:00"


# ── end-to-end outputs with mocked persistence ──────────────────────────────


def test_activation_register_main_writes_identical_shape(monkeypatch, tmp_path) -> None:
    rows = [
        (
            "EMP-1",
            "Synthetic Person",
            "synthetic@korenet.cloud",
            "ACTIVE",
            Decimal("1000.00"),
            "VERIFIED",
            "CLEAR",
            "CLEAR",
            "123456789",
            "Synthetic Person",
            datetime(2026, 9, 1, 10, 0, 0),
        )
    ]
    conn = FakeConn(ACTIVATION_COLUMNS, rows)
    _install(monkeypatch, activation, conn)
    koreids = tmp_path / "koreids.csv"
    with koreids.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["email", "kore_id", "status"])
        writer.writeheader()
        writer.writerow(
            {"email": "synthetic@korenet.cloud", "kore_id": "KID-1", "status": "ACTIVE"}
        )
    output = tmp_path / "register.json"
    monkeypatch.setattr(
        "sys.argv",
        [
            "x",
            "--koreid-list",
            str(koreids),
            "--output",
            str(output),
            "--approved-by",
            "operator",
        ],
    )

    assert activation.main() == 0

    register = json.loads(output.read_text(encoding="utf-8"))
    record = register["employees"]["synthetic@korenet.cloud"]
    assert record["checks"]["taxAndPayrollRecords"] == "PASS"
    assert record["checkEvidence"]["taxAndPayrollRecords"] == (
        "crm_payroll_employees.payslip_generated_at=2026-09-01 10:00:00+00:00"
    )
    assert (
        register["source"]["payroll"]
        == "korenet_crm.public.crm_payroll_employees (read-only)"
    )
    assert conn.commits == 0


def test_kyc_register_main_keeps_fields_and_bit_flag(monkeypatch, tmp_path) -> None:
    rows = [
        (
            "EMP-1",
            "Synthetic Person",
            "synthetic@korenet.cloud",
            "ACTIVE",
            "VERIFIED",
            "CLEAR",
            "CLEAR",
            "LOW",
            datetime(2026, 9, 25, 8, 0, 0),
            "crm-batch-screening",
            True,
            "KID-1",
        ),
        (
            "EMP-2",
            "Other Synthetic",
            "other@korenet.cloud",
            "ACTIVE",
            None,
            None,
            None,
            None,
            None,
            None,
            False,
            None,
        ),
    ]
    conn = FakeConn(KYC_COLUMNS, rows)
    _install(monkeypatch, kyc, conn)
    output = tmp_path / "kyc.json"
    monkeypatch.setattr(
        "sys.argv", ["x", "--output", str(output), "--approved-by", "operator"]
    )

    assert kyc.main() == 0

    document = json.loads(output.read_text(encoding="utf-8"))
    first = document["employees"]["synthetic@korenet.cloud"]
    assert first["crmScreening"]["screenedAt"] == "2026-09-25T08:00:00+00:00"
    assert first["crmScreening"]["residentialAddressOnFile"] is True
    assert first["koreId"] == "KID-1"
    assert first["state"] == kyc.PENDING
    second = document["employees"]["other@korenet.cloud"]
    assert second["crmScreening"]["screenedAt"] is None
    assert second["crmScreening"]["residentialAddressOnFile"] is False
    assert "koreId" not in second
    assert document["source"] == {
        "crmTable": "public.crm_payroll_employees",
        "access": "READ ONLY",
        "providerEvidence": False,
    }
    assert document["summary"] == {"total": 2, "APPROVED": 0, "PENDING": 2, "other": 0}
    assert conn.commits == 0


def test_welcome_packs_main_renders_from_sql_rows(monkeypatch, tmp_path) -> None:
    rows = [
        (
            "EMP-1",
            "Synthetic Person",
            "synthetic@korenet.cloud",
            "ACTIVE",
            "ZAR",
            "123456789",
            "VERIFIED",
            date(2026, 1, 5),
        )
    ]
    conn = FakeConn(WELCOME_COLUMNS, rows)
    _install(monkeypatch, welcome, conn)
    out_dir = tmp_path / "packs"
    monkeypatch.setattr(
        "sys.argv", ["x", "--output", str(out_dir), "--approved-by", "operator"]
    )

    assert welcome.main() == 0

    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["count"] == 1 and manifest["errorCount"] == 0
    pack = manifest["packs"][0]
    assert pack["file"] == "Synthetic_Person_EMP-1.pdf"
    assert pack["kycStatus"] == "VERIFIED"
    assert (out_dir / pack["file"]).read_bytes().startswith(b"%PDF")
    assert conn.commits == 0
