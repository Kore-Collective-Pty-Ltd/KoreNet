from __future__ import annotations

import datetime as dt
import importlib.util
import json
import uuid
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_crm_sql_cutover_resync_001.py"
SPEC = ROOT / "config/runbooks/RB-CRM-SQL-CUTOVER-RESYNC-001.yaml"
ZERO_SHA = "0" * 64
UTC = dt.timezone.utc
SAST = dt.timezone(dt.timedelta(hours=2))


def load_module():
    spec = importlib.util.spec_from_file_location("crm_cutover_resync_runbook", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def module():
    return load_module()


@pytest.fixture(scope="module")
def parity(module):
    try:
        return module.load_parity(ROOT)
    except module.ValidationError as exc:
        if exc.code != "PARITY_TOOL_RETIRED":
            raise
        pytest.skip(f"PostgreSQL-era parity tool retired (SQL Server only): {exc}")


def base_parameters(module, **overrides) -> dict:
    parameters = {
        "executionIntentObject": {"runbookId": module.RUNBOOK_ID, "movesMoney": False},
        "writeFreezeEvidence": "CHG-CRM-FREEZE-TEST",
        "expectedDeltaSha256": ZERO_SHA,
    }
    parameters.update(overrides)
    return parameters


class FakePg:
    """Stands in for the read-only psycopg source; rows mirror parity.pg_rows output."""

    def __init__(
        self,
        tables: dict[str, tuple[list[dict], set]],
        database="korenet_crm",
        read_only=True,
    ):
        self.tables = tables
        self._database = database
        self._read_only = read_only
        self.closed = False

    def database(self):
        return self._database

    def read_only(self):
        return self._read_only

    def rows(self, table):
        rows, columns = self.tables.get(table, ([], set()))
        return [dict(r) for r in rows], set(columns)

    def close(self):
        self.closed = True


# --------------------------------------------------------------------------
# Parameter, DSN and planning unit tests (no database)
# --------------------------------------------------------------------------


def test_pnr_table_excluded_from_default_scope_and_refused_explicitly(
    module, parity
) -> None:
    config = module.validate_parameters(base_parameters(module), parity)
    assert "crm_pnr_go_live_state" not in config["tables"]
    assert len(config["tables"]) == len(parity.CONTRACT) - 1
    with pytest.raises(module.ValidationError, match="excluded"):
        module.validate_parameters(
            base_parameters(
                module, tables=["crm_beneficiaries", "crm_pnr_go_live_state"]
            ),
            parity,
        )


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"writeFreezeEvidence": "  "}, "writeFreezeEvidence"),
        ({"expectedDeltaSha256": "abc"}, "expectedDeltaSha256"),
        ({"maxRows": 0}, "maxRows"),
        ({"maxRows": True}, "maxRows"),
        ({"execute": "yes"}, "execute"),
        ({"tables": ["crm_nope"]}, "not contract tables"),
        ({"tables": []}, "tables"),
        ({"sqlServer": "evil.example.com"}, "sqlServer"),
        ({"database": "KoreNetProd;DROP"}, "database"),
        ({"deleteOrphans": True}, "unsupported"),
        (
            {
                "executionIntentObject": {
                    "runbookId": "RB-CRM-SQL-CUTOVER-RESYNC-001",
                    "movesMoney": True,
                }
            },
            "executionIntentObject",
        ),
    ],
)
def test_parameter_validation_refuses(module, parity, overrides, message) -> None:
    with pytest.raises(module.ValidationError, match=message):
        module.validate_parameters(base_parameters(module, **overrides), parity)


@pytest.mark.parametrize(
    "fragment",
    [
        "UID=sa;PWD=secret",
        "Password=secret",
        "Authentication=ActiveDirectoryPassword",
        "User ID=sa",
    ],
)
def test_password_dsn_refused_before_any_connection(
    module, monkeypatch, fragment
) -> None:
    dsn = f"Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;{fragment};"
    with pytest.raises(module.ValidationError, match="Entra token"):
        module.check_sql_binding(
            dsn, module.DEFAULT_SQL_SERVER, module.DEFAULT_SQL_DATABASE
        )
    monkeypatch.setenv(module.SQL_BINDING, dsn)

    def no_pg(parity):  # pragma: no cover - must not be reached
        raise AssertionError("PostgreSQL connection attempted despite a password DSN")

    code, event = module.run(
        base_parameters(module), ROOT, "corr-pwd", connect_pg=no_pg
    )
    assert code == 4 and event["result"] == "REJECTED"
    assert "secret" not in json.dumps(event)


def test_sql_binding_must_match_parameters_and_dsn_is_built_without_secret(
    module,
) -> None:
    module.check_sql_binding("", module.DEFAULT_SQL_SERVER, "KoreNetProd")
    module.check_sql_binding(
        "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;Encrypt=yes;",
        module.DEFAULT_SQL_SERVER,
        "KoreNetProd",
    )
    with pytest.raises(module.ValidationError, match="not the requested"):
        module.check_sql_binding(
            "Server=tcp:other.database.windows.net,1433;Database=KoreNetProd;",
            module.DEFAULT_SQL_SERVER,
            "KoreNetProd",
        )
    with pytest.raises(module.ValidationError, match="not the requested"):
        module.check_sql_binding(
            "Server=tcp:korenet-sql-san-prod.database.windows.net;Database=Other;",
            module.DEFAULT_SQL_SERVER,
            "KoreNetProd",
        )
    dsn18 = module.build_sql_dsn(
        module.DEFAULT_SQL_SERVER,
        "KoreNetProd",
        ["ODBC Driver 17 for SQL Server", "ODBC Driver 18 for SQL Server"],
    )
    assert dsn18.startswith(
        "Driver={ODBC Driver 18 for SQL Server};Server=tcp:korenet-sql-san-prod"
    )
    assert "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;" in dsn18
    assert "pwd" not in dsn18.lower() and "uid" not in dsn18.lower()
    dsn17 = module.build_sql_dsn(
        module.DEFAULT_SQL_SERVER, "KoreNetProd", ["ODBC Driver 17 for SQL Server"]
    )
    assert dsn17.startswith("Driver={ODBC Driver 17 for SQL Server};")
    with pytest.raises(module.ValidationError, match="ODBC Driver"):
        module.build_sql_dsn(module.DEFAULT_SQL_SERVER, "KoreNetProd", ["SQL Server"])


def _ben(i: int, paid: str, stamp: dt.datetime) -> dict:
    return {
        "id": uuid.UUID(int=i),
        "beneficiary_id": f"BEN-{i:04d}",
        "name": f"Beneficiary {i}",
        "total_paid_zar": Decimal(paid),
        "last_payment_at": stamp,
    }


BEN_COLS = {"id", "beneficiary_id", "name", "total_paid_zar", "last_payment_at"}
SQL_BEN_COLS = {
    c: {
        "type": "datetime2" if c == "last_payment_at" else "x",
        "identity": False,
        "computed": False,
    }
    for c in BEN_COLS
}


def _plan(module, parity, pg_rows, sql_rows, pg_cols=BEN_COLS, sql_cols=None):
    return module.plan_table(
        parity,
        "crm_beneficiaries",
        pg_rows,
        set(pg_cols),
        sql_rows,
        sql_cols or SQL_BEN_COLS,
    )


def test_plan_hash_is_deterministic_and_binds_keys_and_values(module, parity) -> None:
    stamp = dt.datetime(2026, 10, 12, 9, 0, tzinfo=SAST)
    pg = [_ben(1, "10.50", stamp), _ben(2, "20.00", stamp), _ben(3, "1.00", stamp)]
    sql = [
        _ben(1, "10.50", stamp.astimezone(UTC).replace(tzinfo=None)),
        _ben(2, "19.00", stamp),
    ]
    first = _plan(module, parity, pg, sql)
    assert "problems" not in first
    assert len(first["inserts"]) == 1 and len(first["updates"]) == 1
    assert first["changedColumns"] == {"total_paid_zar": 1}
    again = _plan(module, parity, list(reversed(pg)), list(reversed(sql)))
    assert module.plan_sha256([first]) == module.plan_sha256([again])
    moved = [_ben(1, "10.50", stamp), _ben(2, "20.00", stamp), _ben(3, "1.01", stamp)]
    assert module.plan_sha256(
        [_plan(module, parity, moved, sql)]
    ) != module.plan_sha256([first])
    clean = _plan(module, parity, pg, pg)
    assert clean["inserts"] == [] and clean["updates"] == []
    assert module.plan_sha256([clean]) == module.plan_sha256(
        [_plan(module, parity, pg, pg)]
    )


def test_plan_refuses_only_in_sql_rows(module, parity) -> None:
    stamp = dt.datetime(2026, 10, 12, tzinfo=UTC)
    plan = _plan(
        module,
        parity,
        [_ben(1, "1", stamp)],
        [_ben(1, "1", stamp), _ben(9, "9", stamp)],
    )
    assert plan["onlyInSql"] == 1
    assert any("only in SQL" in p for p in plan["problems"])


def test_plan_refuses_duplicate_keys_on_either_side(module, parity) -> None:
    stamp = dt.datetime(2026, 10, 12, tzinfo=UTC)
    row = _ben(1, "1", stamp)
    assert "duplicate keys" in _plan(module, parity, [row, dict(row)], [])["problems"]
    assert (
        "duplicate keys" in _plan(module, parity, [row], [row, dict(row)])["problems"]
    )


def test_populated_pg_column_missing_in_sql_refuses_but_null_one_is_skipped(
    module, parity
) -> None:
    stamp = dt.datetime(2026, 10, 12, tzinfo=UTC)
    rows = [dict(_ben(1, "1", stamp), status=None)]
    skipped = _plan(module, parity, rows, [], pg_cols=BEN_COLS | {"status"})
    assert "problems" not in skipped
    assert "status" in skipped["contractColumnsAbsentSkipped"]
    rows[0]["status"] = "ACTIVE"
    refused = _plan(module, parity, rows, [], pg_cols=BEN_COLS | {"status"})
    assert refused["pgColumnsWithoutSqlCounterpart"] == {"status": 1}
    assert refused["problems"]


def test_bind_value_types(module, parity) -> None:
    spec = parity.CONTRACT["crm_beneficiaries"]
    aware = dt.datetime(2026, 10, 12, 11, 15, 30, 123456, tzinfo=SAST)
    assert module.bind_value(
        aware, spec["last_payment_at"], "datetime2"
    ) == dt.datetime(2026, 10, 12, 9, 15, 30, 123456)
    assert module.bind_value(aware, spec["last_payment_at"], "datetimeoffset") == (
        "2026-10-12 11:15:30.123456+02:00"
    )
    value = Decimal("12345678901234.56")
    assert module.bind_value(value, spec["total_paid_zar"], "numeric") is value
    assert module.bind_value(uuid.UUID(int=5), spec["id"], "uniqueidentifier") == str(
        uuid.UUID(int=5)
    )
    assert (
        module.bind_value(True, {"json": False, "sourceType": "BOOLEAN"}, "bit") is True
    )
    text_array = parity.CONTRACT["crm_instruments"]["enterprise_modifiers"]
    assert module.bind_value('["a", "b"]', text_array, "nvarchar") == '["a", "b"]'
    assert json.loads(module.bind_value(["a", "b"], text_array, "nvarchar")) == [
        "a",
        "b",
    ]


def test_main_rejects_wrong_confirmation_phrase(module, monkeypatch) -> None:
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv(
        "KORENET_CONFIRMATION_PHRASE", "CONFIRM RUNBOOK EXECUTION: OTHER"
    )
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS", json.dumps(base_parameters(module))
    )
    assert module.main() == 3


def test_retired_parity_tool_refuses_run_before_any_connection(module) -> None:
    try:
        module.load_parity(ROOT)
    except module.ValidationError as exc:
        if exc.code != "PARITY_TOOL_RETIRED":
            raise
    else:
        pytest.skip("parity tool is not retired")

    def no_connection(*_args):  # pragma: no cover - must not be reached
        raise AssertionError("database connection attempted with a retired parity tool")

    code, event = module.run(
        base_parameters(module, execute=True),
        ROOT,
        "corr-retired",
        connect_sql=no_connection,
        connect_pg=no_connection,
    )
    assert code == 4
    assert event["result"] == "REJECTED" and event["status"] == "FAIL"
    assert event["errorCode"] == "PARITY_TOOL_RETIRED"
    assert event["errorTopic"] == "korenet-infrastructure-errors"
    assert event["movesMoney"] is False


def test_spec_contract() -> None:
    yaml = pytest.importorskip("yaml")
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    assert spec["runbookId"] == "RB-CRM-SQL-CUTOVER-RESYNC-001"
    assert spec["risk"] == "HIGH"
    assert (
        spec["confirmationPhrase"]
        == "CONFIRM RUNBOOK EXECUTION: RB-CRM-SQL-CUTOVER-RESYNC-001"
    )
    contract = spec["contract"]
    assert contract["movesMoney"] is False
    assert contract["submitsBankInstructions"] is False
    assert contract["passwordAuthenticationAllowed"] is False
    for key in (
        "idempotent",
        "pnrPreflightRequired",
        "approvalEnvelopeRequired",
        "executionIntentRequired",
        "confirmationPhraseRequired",
        "dryRunByDefault",
    ):
        assert contract[key] is True, key
    assert spec["requiredParameters"] == [
        "executionIntentObject",
        "writeFreezeEvidence",
        "expectedDeltaSha256",
    ]
    assert any("RB-CRM-SQL-SCHEMA-ALIGN-001" in p for p in spec["prerequisites"])
    assert spec["source"]["binding"] == "KORENET_CRM_PG_CONNECTION_STRING"
    for path in spec["implementation"]["packagedSupport"]:
        assert (ROOT / path).is_file(), path


def test_executor_registers_discovers_dispatches_and_packages_runbook() -> None:
    executor = (ROOT / "Tools/runbook-executor/src/index.ts").read_text(
        encoding="utf-8"
    )
    registry = (ROOT / "Tools/runbook-executor/src/scriptRunbookRegistry.ts").read_text(
        encoding="utf-8"
    )
    dockerfile = (ROOT / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )
    stage = (ROOT / "Scripts/deploy/stage-runbook-executor-context.ps1").read_text(
        encoding="utf-8"
    )

    assert (
        "const CRM_SQL_CUTOVER_RESYNC_RUNBOOK_ID = 'RB-CRM-SQL-CUTOVER-RESYNC-001'"
        in executor
    )
    assert executor.count("runbookId: CRM_SQL_CUTOVER_RESYNC_RUNBOOK_ID") == 2
    assert "runbookId === CRM_SQL_CUTOVER_RESYNC_RUNBOOK_ID" in executor
    assert "RUNBOOK_DISABLE_CRM_SQL_CUTOVER_RESYNC" in executor
    assert "Scripts', 'rb_crm_sql_cutover_resync_001.py" in executor
    assert "CONFIRM RUNBOOK EXECUTION: RB-CRM-SQL-CUTOVER-RESYNC-001" in executor
    assert (
        "'RB-CRM-SQL-CUTOVER-RESYNC-001': 'Scripts/rb_crm_sql_cutover_resync_001.py'"
        in registry
    )
    assert "find_spec('psycopg') is None" in dockerfile
    for path in (
        "Scripts/rb_crm_sql_cutover_resync_001.py",
        "config/runbooks/RB-CRM-SQL-CUTOVER-RESYNC-001.yaml",
        "services/crm-portal/tools/crm_parity.py",
        "services/crm-portal/main_schema.py",
        "services/crm-portal/main_schema_contract.json",
        "services/crm-portal/import_preflight.py",
        "services/crm-portal/import_source_queries.py",
        "services/crm-portal/sqlserver_store.py",
    ):
        assert f"COPY {path} ./{path}" in dockerfile
        assert f'"{path}"' in stage


# --------------------------------------------------------------------------
# Real Azure SQL target with an injected PostgreSQL row source.
# --------------------------------------------------------------------------

TABLES = [
    "crm_beneficiaries",
    "crm_emergency_payroll_cases",
    "crm_instruments",
    "crm_schema_migrations",
]

FIXTURE_DDL = [
    "CREATE SCHEMA crm",
    """CREATE TABLE crm.crm_beneficiaries (
        id UNIQUEIDENTIFIER NOT NULL PRIMARY KEY,
        beneficiary_id NVARCHAR(200) NOT NULL,
        name NVARCHAR(MAX) NOT NULL,
        status NVARCHAR(MAX) NULL,
        total_paid_zar NUMERIC(20, 2) NULL,
        last_payment_at DATETIME2(6) NULL,
        created_at DATETIME2(6) NULL)""",
    """CREATE TABLE crm.crm_instruments (
        id UNIQUEIDENTIFIER NOT NULL PRIMARY KEY,
        instrument_id NVARCHAR(200) NOT NULL,
        name NVARCHAR(MAX) NOT NULL,
        instrument_type NVARCHAR(MAX) NOT NULL,
        face_value NUMERIC(20, 2) NULL,
        enterprise_modifiers NVARCHAR(MAX) NULL,
        updated_at DATETIME2(6) NULL)""",
    """CREATE TABLE crm.crm_emergency_payroll_cases (
        case_id NVARCHAR(200) NOT NULL PRIMARY KEY,
        ticket_id NVARCHAR(200) NOT NULL,
        payload NVARCHAR(MAX) NOT NULL,
        execution_status NVARCHAR(MAX) NULL,
        created_at DATETIME2(6) NULL,
        updated_at DATETIMEOFFSET(6) NULL)""",
    """CREATE TABLE crm.crm_schema_migrations (
        id BIGINT IDENTITY(1, 1) NOT NULL PRIMARY KEY,
        batch NVARCHAR(MAX) NOT NULL,
        stmt_index INT NOT NULL,
        fingerprint NVARCHAR(MAX) NOT NULL,
        status NVARCHAR(MAX) NOT NULL,
        error_msg NVARCHAR(MAX) NULL,
        applied_at DATETIME2(6) NULL)""",
]

T_OLD = dt.datetime(2026, 10, 3, 6, 0, 0, 0, tzinfo=UTC)
T_NEW = dt.datetime(
    2026, 10, 12, 11, 22, 14, 654321, tzinfo=SAST
)  # 09:22:14.654321 UTC


def _pg_source_rows() -> dict[str, tuple[list[dict], set]]:
    bens = [
        {
            "id": uuid.UUID(int=1),
            "beneficiary_id": "BEN-1",
            "name": "One",
            "status": "ACTIVE",
            "total_paid_zar": Decimal("100.10"),
            "last_payment_at": T_OLD,
            "created_at": T_OLD,
        },
        {
            "id": uuid.UUID(int=2),
            "beneficiary_id": "BEN-2",
            "name": "Two",
            "status": None,
            "total_paid_zar": Decimal("123456789012345678.99"),
            "last_payment_at": T_NEW,
            "created_at": T_NEW,
        },
    ]
    instruments = [
        {
            "id": uuid.UUID(int=10),
            "instrument_id": "INS-10",
            "name": "Note",
            "instrument_type": "NCD",
            "face_value": Decimal("1000000.00"),
            "enterprise_modifiers": '["alpha", "beta"]',
            "updated_at": T_NEW,
        },
        {
            "id": uuid.UUID(int=11),
            "instrument_id": "INS-11",
            "name": "Bond",
            "instrument_type": "BOND",
            "face_value": Decimal("0.01"),
            "enterprise_modifiers": None,
            "updated_at": T_OLD,
        },
    ]
    cases = [
        {
            "case_id": "EP-1",
            "ticket_id": "T-1",
            "payload": '{"amount": "12.34", "currency": "ZAR"}',
            "execution_status": "PENDING",
            "created_at": T_OLD,
            "updated_at": T_NEW,
        },
    ]
    migrations = [
        {
            "id": 1,
            "batch": "b1",
            "stmt_index": 0,
            "fingerprint": "f1",
            "status": "applied",
            "error_msg": None,
            "applied_at": T_OLD,
        },
        {
            "id": 2,
            "batch": "b2",
            "stmt_index": 0,
            "fingerprint": "f2",
            "status": "applied",
            "error_msg": None,
            "applied_at": T_NEW,
        },
    ]

    def cols(rows):
        return set(rows[0])

    return {
        "crm_beneficiaries": (bens, cols(bens)),
        "crm_instruments": (instruments, cols(instruments)),
        "crm_emergency_payroll_cases": (cases, cols(cases)),
        "crm_schema_migrations": (migrations, cols(migrations)),
    }


def _seed_old_snapshot(connection) -> None:
    cursor = connection.cursor()
    old = T_OLD.replace(tzinfo=None)
    cursor.execute(
        "INSERT INTO crm.crm_beneficiaries (id, beneficiary_id, name, status, total_paid_zar, "
        "last_payment_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (str(uuid.UUID(int=1)), "BEN-1", "One", "ACTIVE", Decimal("100.10"), old, old),
    )
    cursor.execute(
        "INSERT INTO crm.crm_instruments (id, instrument_id, name, instrument_type, face_value, "
        "enterprise_modifiers, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            str(uuid.UUID(int=10)),
            "INS-10",
            "Note",
            "NCD",
            Decimal("1000000.00"),
            '["alpha","beta"]',
            old,
        ),
    )
    cursor.execute(
        "INSERT INTO crm.crm_instruments (id, instrument_id, name, instrument_type, face_value, "
        "enterprise_modifiers, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (str(uuid.UUID(int=11)), "INS-11", "Bond", "BOND", Decimal("0.01"), None, old),
    )
    cursor.execute(
        "INSERT INTO crm.crm_schema_migrations (batch, stmt_index, fingerprint, status, error_msg, applied_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        ("b1", 0, "f1", "applied", None, old),
    )


@pytest.fixture()
def azure_sql_db(module, parity, monkeypatch):
    """Disposable Azure SQL database (fixture name kept for the dependent tests)."""
    from korenet_infrastructure.testing.azure_sql import disposable_database

    with disposable_database("CrmResyncRbTest", monkeypatch) as db:
        opened = []

        def connect():
            connection = db.connect(autocommit=True)
            opened.append(connection)
            return connection

        monkeypatch.delenv(module.SQL_BINDING, raising=False)
        try:
            setup = connect()
            for statement in FIXTURE_DDL:
                setup.cursor().execute(statement)
            _seed_old_snapshot(setup)
            yield {"name": db.name, "connect": connect}
        finally:
            for connection in opened:
                try:
                    connection.close()
                except Exception:
                    pass


def _run(module, db, pg, *, execute=False, sha=ZERO_SHA, setup=None, **overrides):
    params = base_parameters(
        module,
        execute=execute,
        expectedDeltaSha256=sha,
        tables=TABLES,
        database=db["name"],
    )
    params.update(overrides)

    def sql_factory(server, database):
        connection = db["connect"]()
        if setup:
            setup(connection)
        return connection, None

    return module.run(
        params, ROOT, f"corr-{uuid.uuid4().hex[:8]}", sql_factory, lambda parity: pg
    )


def _state(connection) -> dict:
    cursor = connection.cursor()
    out = {}
    for table, key in (
        ("crm_beneficiaries", "id"),
        ("crm_instruments", "id"),
        ("crm_emergency_payroll_cases", "case_id"),
        ("crm_schema_migrations", "id"),
    ):
        rows = cursor.execute(
            f"SELECT * FROM crm.[{table}] ORDER BY [{key}]"
        ).fetchall()
        out[table] = [tuple(r) for r in rows]
    return out


def test_azure_sql_dry_run_plans_without_writes_then_execute_applies_exactly(
    module, azure_sql_db
) -> None:
    pg = FakePg(_pg_source_rows())
    probe = azure_sql_db["connect"]()
    before = _state(probe)

    code, dry = _run(module, azure_sql_db, pg)
    assert code == 0, dry
    assert dry["status"] == "PASS" and dry["mode"] == "DRY_RUN"
    assert dry["expectedDeltaSha256Matches"] is False
    assert dry["plannedRows"] == {"insertIntoSql": 3, "updateInSql": 1, "total": 4}
    assert dry["sqlTarget"]["schemaPermissions"] == {
        "SELECT": 1,
        "INSERT": 1,
        "UPDATE": 1,
    }
    assert dry["sqlTarget"]["principal"]
    assert dry["pgSource"] == {
        "database": "korenet_crm",
        "schema": "public",
        "readOnly": True,
    }
    per_table = {t["table"]: t for t in dry["tables"]}
    assert per_table["crm_instruments"]["changedColumns"] == {"updated_at": 1}
    assert per_table["crm_schema_migrations"]["insertIntoSql"] == 1
    serialized = json.dumps(dry, default=str)
    assert (
        "BEN-2" not in serialized
        and "EP-1" not in serialized
        and "INS-10" not in serialized
    )
    assert _state(probe) == before

    # A SHA mismatch refuses with no writes.
    code, refused = _run(module, azure_sql_db, pg, execute=True, sha="f" * 64)
    assert code == 4 and refused["errorCode"] == "PLAN_SHA_MISMATCH"
    assert _state(probe) == before

    code, done = _run(module, azure_sql_db, pg, execute=True, sha=dry["planSha256"])
    assert code == 0, done
    assert done["status"] == "PASS" and done["mode"] == "EXECUTE"
    assert done["applied"] == {
        "crm_beneficiaries": {"inserted": 1, "updated": 0},
        "crm_emergency_payroll_cases": {"inserted": 1, "updated": 0},
        "crm_instruments": {"inserted": 0, "updated": 1},
        "crm_schema_migrations": {"inserted": 1, "updated": 0},
    }
    assert done["verification"]["residualDelta"] == 0
    assert done["after"]["crm_beneficiaries"] == {"sqlCount": 2, "pgCount": 2}

    cursor = probe.cursor()
    paid, last = cursor.execute(
        "SELECT total_paid_zar, last_payment_at FROM crm.crm_beneficiaries WHERE beneficiary_id = N'BEN-2'"
    ).fetchone()
    assert paid == Decimal("123456789012345678.99")
    assert last == dt.datetime(
        2026, 10, 12, 9, 22, 14, 654321
    )  # aware SAST -> same UTC instant
    assert cursor.execute(
        "SELECT updated_at FROM crm.crm_instruments WHERE instrument_id = N'INS-10'"
    ).fetchone()[0] == dt.datetime(2026, 10, 12, 9, 22, 14, 654321)
    payload, case_updated = cursor.execute(
        "SELECT payload, CAST(updated_at AS NVARCHAR(40)) FROM crm.crm_emergency_payroll_cases "
        "WHERE case_id = N'EP-1'"
    ).fetchone()
    assert json.loads(payload) == {"amount": "12.34", "currency": "ZAR"}
    assert (
        case_updated == "2026-10-12 11:22:14.654321 +02:00"
    )  # datetimeoffset keeps the aware value
    assert [
        r[0]
        for r in cursor.execute(
            "SELECT id FROM crm.crm_schema_migrations ORDER BY id"
        ).fetchall()
    ] == [1, 2]

    # Idempotent: a rerun plans an empty delta and executes as a no-op.
    code, rerun = _run(module, azure_sql_db, pg)
    assert code == 0 and rerun["plannedRows"]["total"] == 0
    code, noop = _run(module, azure_sql_db, pg, execute=True, sha=rerun["planSha256"])
    assert code == 0 and noop["applied"] == {}


def test_azure_sql_refuses_rows_only_in_sql_without_writes(
    module, azure_sql_db
) -> None:
    probe = azure_sql_db["connect"]()
    probe.cursor().execute(
        "INSERT INTO crm.crm_beneficiaries (id, beneficiary_id, name) VALUES (?, N'BEN-99', N'Orphan')",
        (str(uuid.UUID(int=99)),),
    )
    before = _state(probe)
    code, event = _run(module, azure_sql_db, FakePg(_pg_source_rows()))
    assert code == 4 and event["errorCode"] == "UNSAFE_DELTA"
    assert {t["table"]: t["onlyInSql"] for t in event["tables"]}[
        "crm_beneficiaries"
    ] == 1
    assert _state(probe) == before


def test_azure_sql_refuses_above_max_rows(module, azure_sql_db) -> None:
    code, event = _run(module, azure_sql_db, FakePg(_pg_source_rows()), maxRows=3)
    assert code == 4 and event["errorCode"] == "MAX_ROWS_EXCEEDED"


def test_azure_sql_refuses_wrong_databases(module, azure_sql_db) -> None:
    pg = FakePg(_pg_source_rows())
    params = dict(database="KoreNetProd")
    code, event = _run(module, azure_sql_db, pg, **params)
    assert code == 4 and "KoreNetProd" in event["reason"]
    code, event = _run(
        module, azure_sql_db, FakePg(_pg_source_rows(), database="other")
    )
    assert code == 4 and "korenet_crm" in event["reason"]
    code, event = _run(module, azure_sql_db, FakePg(_pg_source_rows(), read_only=False))
    assert code == 4 and "read-only" in event["reason"]


def test_azure_sql_missing_write_permission_fails_closed_before_writes(
    module, azure_sql_db
) -> None:
    probe = azure_sql_db["connect"]()
    probe.cursor().execute("CREATE USER resync_reader WITHOUT LOGIN")
    probe.cursor().execute("GRANT SELECT ON SCHEMA::crm TO resync_reader")
    before = _state(probe)

    def impersonate(connection):
        connection.cursor().execute("EXECUTE AS USER = N'resync_reader'")

    code, dry = _run(module, azure_sql_db, FakePg(_pg_source_rows()))
    assert code == 0
    code, event = _run(
        module,
        azure_sql_db,
        FakePg(_pg_source_rows()),
        execute=True,
        sha=dry["planSha256"],
        setup=impersonate,
    )
    assert code == 4 and event["errorCode"] == "MISSING_PERMISSION"
    assert event["sqlTarget"]["schemaPermissions"] == {
        "SELECT": 1,
        "INSERT": 0,
        "UPDATE": 0,
    }
    assert _state(probe) == before


def test_azure_sql_post_verification_failure_rolls_back_everything(
    module, azure_sql_db, monkeypatch
) -> None:
    pg = FakePg(_pg_source_rows())
    probe = azure_sql_db["connect"]()
    before = _state(probe)
    code, dry = _run(module, azure_sql_db, pg)
    assert code == 0
    original = module.apply_table

    def apply_then_corrupt(connection, parity, plan, pg_data):
        counts = original(connection, parity, plan, pg_data)
        if plan["table"] == "crm_schema_migrations":
            connection.cursor().execute(
                "UPDATE crm.crm_beneficiaries SET name = N'drift'"
            )
        return counts

    monkeypatch.setattr(module, "apply_table", apply_then_corrupt)
    code, event = _run(module, azure_sql_db, pg, execute=True, sha=dry["planSha256"])
    assert code == 5 and event["rolledBack"] is True
    assert "residual" in event["error"]
    assert _state(probe) == before
