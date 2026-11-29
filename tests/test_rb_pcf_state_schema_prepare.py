from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services/payment-confirmation-fabric/tests"))
from test_state_mssql import _sql_test_database, isolated_sql_dsn, real_state_store

spec = importlib.util.spec_from_file_location(
    "pcf_schema_runbook", ROOT / "Scripts/rb_pcf_state_schema_prepare_001.py"
)
runbook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runbook)


def schema_hash():
    return hashlib.sha256((ROOT / runbook.MIGRATION).read_bytes()).hexdigest()


@pytest.fixture
def context(monkeypatch):
    correlation = str(uuid4())
    parameters = {
        "schemaSha256": schema_hash(),
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": runbook.ACTION,
            "movesMoney": False,
            "setsCustomerVisible": False,
        },
    }
    monkeypatch.setenv("KORENET_CORRELATION_ID", correlation)
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv(
        "KORENET_CONFIRMATION_PHRASE",
        f"CONFIRM RUNBOOK EXECUTION: {runbook.RUNBOOK_ID}",
    )
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    return correlation, parameters


def test_defaults_to_dry_run(context):
    assert runbook.validate_context() == (context[0], schema_hash(), False)


@pytest.mark.parametrize(
    "extra", [{"database": "other"}, {"execute": "true"}, {"schemaSha256": "bad"}]
)
def test_parameter_contract_rejects_overrides(context, monkeypatch, extra):
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS", json.dumps({**context[1], **extra})
    )
    with pytest.raises(runbook.ValidationError):
        runbook.validate_context()


@pytest.mark.parametrize(
    "name,value",
    [
        ("KORENET_CONFIRMATION_PHRASE", "go ahead"),
        ("KORENET_RUNBOOK_ID", "other"),
        ("KORENET_CORRELATION_ID", "bad"),
    ],
)
def test_rejects_invalid_context(context, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(runbook.ValidationError):
        runbook.validate_context()


def test_schema_hash_is_required_before_connecting():
    with pytest.raises(runbook.ValidationError, match="hash mismatch"):
        runbook.execute(ROOT, "0" * 64, True, lambda: pytest.fail("must not connect"))


class Connection:
    def __init__(self, row=None):
        self.row = row or (runbook.DATABASE, 1, 1, 1, 1, 1)
        self.statements = []
        self.commits = 0
        self.rollbacks = 0

    def cursor(self):
        return self

    def execute(self, statement):
        self.statements.append(statement)
        return self

    def fetchone(self):
        return self.row

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        pass


def test_dry_run_executes_no_ddl():
    connection = Connection()
    assert (
        runbook.execute(ROOT, schema_hash(), False, lambda: connection)["mode"]
        == "DRY_RUN"
    )
    assert all(statement.startswith("SELECT ") for statement in connection.statements)
    assert connection.commits == 0


@pytest.mark.parametrize("sqlstate", ["HYT00", "28000", "42S02"])
def test_failure_emits_sqlstate_without_exception_message(
    context, monkeypatch, capsys, sqlstate
):
    def fail(*args, **kwargs):
        raise RuntimeError(
            sqlstate, "Password=synthetic-secret;AccessToken=synthetic-token"
        )

    monkeypatch.setattr(runbook, "execute", fail)
    assert runbook.main() == 1
    output = capsys.readouterr().out
    payload = json.loads(output)
    assert payload["sqlState"] == sqlstate
    assert payload["errorType"] == "RuntimeError"
    assert payload["status"] == "FAILED"
    assert payload["correlationId"] == context[0]
    assert "synthetic-secret" not in output
    assert "synthetic-token" not in output


def test_failure_does_not_treat_exception_text_as_sqlstate(
    context, monkeypatch, capsys
):
    def fail(*args, **kwargs):
        raise RuntimeError("Password=synthetic-secret")

    monkeypatch.setattr(runbook, "execute", fail)
    assert runbook.main() == 1
    output = capsys.readouterr().out
    assert "sqlState" not in json.loads(output)
    assert "synthetic-secret" not in output


@pytest.mark.parametrize(
    "row",
    [
        ("other", 1, 1, 1, 1, 1),
        (runbook.DATABASE, 1, 0, 1, 1, 1),
        (runbook.DATABASE, 1, 1, 0, 1, 1),
        (runbook.DATABASE, None, 1, 1, 0, None),
        (runbook.DATABASE, 1, 1, 1, 1, 0),
    ],
)
def test_target_and_permissions_fail_before_ddl(row):
    connection = Connection(row)
    with pytest.raises(runbook.ValidationError):
        runbook.execute(ROOT, schema_hash(), True, lambda: connection)
    assert connection.commits == 0
    assert connection.rollbacks == 1
    assert len(connection.statements) == 1


def test_post_ddl_failure_rolls_back(monkeypatch):
    connection = Connection()

    def reject(_connection):
        raise runbook.ValidationError("incompatible schema")

    monkeypatch.setattr(runbook, "verify_schema", reject)
    with pytest.raises(runbook.ValidationError, match="incompatible"):
        runbook.execute(ROOT, schema_hash(), True, lambda: connection)
    assert connection.commits == 0
    assert connection.rollbacks == 1
    assert "CREATE TABLE pcf.StateRecords" in connection.statements[-1]
    assert "COMMIT TRANSACTION" not in connection.statements[-1]


def test_schema_handler_registration_spec_and_packaging():
    import yaml

    executor = ROOT / "Tools/runbook-executor"
    index = (executor / "src/index.ts").read_text(encoding="utf-8")
    mapping = (executor / "src/scriptRunbookRegistry.ts").read_text(encoding="utf-8")
    dockerfile = (executor / "Dockerfile").read_text(encoding="utf-8")
    payload_manifest = (executor / "runtime-payload-manifest.txt").read_text(
        encoding="utf-8"
    )
    packaged = {
        line.split("|", 1)[0] for line in payload_manifest.splitlines() if "|" in line
    }
    staging = (ROOT / "Scripts/deploy/stage-runbook-executor-context.ps1").read_text(
        encoding="utf-8"
    )
    specification = yaml.safe_load(
        (ROOT / f"config/runbooks/{runbook.RUNBOOK_ID}.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert specification["fixedTarget"]["database"] == runbook.DATABASE
    assert specification["fixedTarget"]["server"] == runbook.SERVER
    # owner-directive-2026-11-22 amended this runbook to live-production
    # posture (79443ce60c); the contract must carry that amendment explicitly.
    assert specification["contract"]["dryRunByDefault"] is False
    assert specification["contract"]["amendedBy"] == "owner-directive-2026-11-22"
    assert specification["contract"]["executablePosture"] == "live-production"
    assert specification["contract"]["pnrPreflightRequired"] is True
    assert specification["contract"]["approvalEnvelopeRequired"] is True
    assert specification["requiredParameters"] == [
        "schemaSha256",
        "executionIntentObject",
    ]
    assert index.count("runbookId: PCF_STATE_SCHEMA_PREPARE_RUNBOOK_ID") == 2
    assert "runbookId === PCF_STATE_SCHEMA_PREPARE_RUNBOOK_ID" in index
    pcf_branch = index.split(
        "} else if (runbookId === PCF_STATE_SCHEMA_PREPARE_RUNBOOK_ID) {", 1
    )[1].split("} else if (runbookId === CRM_SQL_SCHEMA_ALIGN_RUNBOOK_ID)", 1)[0]
    assert "await dispatchSimplePythonRunbookAsync(" in pcf_branch
    assert "sanitizedPcfSchemaDiagnostic(dispatched.stdoutTail, corrId)" in pcf_branch
    assert pcf_branch.index("PCF schema handler outcome") < pcf_branch.index(
        "await publishAuditEvent"
    )
    assert (
        f"'{runbook.RUNBOOK_ID}': 'Scripts/rb_pcf_state_schema_prepare_001.py'"
        in mapping
    )
    for artifact in (
        "Scripts/rb_pcf_state_schema_prepare_001.py",
        f"config/runbooks/{runbook.RUNBOOK_ID}.yaml",
        runbook.MIGRATION.as_posix(),
    ):
        assert artifact in packaged
        assert artifact in staging
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    freeze = (executor / "src/changeFreeze.ts").read_text(encoding="utf-8")
    assert runbook.RUNBOOK_ID not in freeze


def test_sql_schema_prepare_is_atomic_and_preserves_existing_records(
    isolated_sql_dsn, monkeypatch
):
    from contextlib import closing

    import pyodbc

    database = _sql_test_database(isolated_sql_dsn)
    monkeypatch.setattr(runbook, "DATABASE", database)
    connect = lambda: pyodbc.connect(isolated_sql_dsn, autocommit=False, timeout=3)
    with closing(pyodbc.connect(isolated_sql_dsn, autocommit=True, timeout=3)) as admin:
        admin.cursor().execute(
            "DROP TABLE pcf.StateHistory; DROP TABLE pcf.StateRecords;"
        )
        assert (
            runbook.execute(ROOT, schema_hash(), False, connect)["schemaPrepared"]
            is False
        )
        assert (
            admin.cursor()
            .execute("SELECT OBJECT_ID(N'pcf.StateRecords',N'U')")
            .fetchone()[0]
            is None
        )
        verify = runbook.verify_schema

        def reject(connection):
            verify(connection)
            raise runbook.ValidationError("Synthetic post-DDL verification failure")

        monkeypatch.setattr(runbook, "verify_schema", reject)
        with pytest.raises(runbook.ValidationError, match="Synthetic"):
            runbook.execute(ROOT, schema_hash(), True, connect)
        assert (
            admin.cursor()
            .execute("SELECT OBJECT_ID(N'pcf.StateRecords',N'U')")
            .fetchone()[0]
            is None
        )
        assert (
            admin.cursor()
            .execute("SELECT OBJECT_ID(N'pcf.StateHistory',N'U')")
            .fetchone()[0]
            is None
        )
        monkeypatch.setattr(runbook, "verify_schema", verify)
        assert (
            runbook.execute(ROOT, schema_hash(), True, connect)["schemaPrepared"]
            is True
        )
        tenant = str(uuid4())
        store = real_state_store(isolated_sql_dsn, tenant, [])
        payload = {
            "originalIdentifier": "unchanged",
            "exactValue": "1.000000000000000001",
        }
        store.save(
            "CASE_STATE",
            "original-record",
            payload,
            expected_version=0,
            operation_id="initial",
            correlation_id="schema-prepare-test",
        )
        assert (
            runbook.execute(ROOT, schema_hash(), True, connect)["schemaPrepared"]
            is True
        )
        assert store.load("CASE_STATE", "original-record") == (1, payload)
        assert (
            admin.cursor()
            .execute("SELECT COUNT(*) FROM pcf.StateHistory WHERE TenantId=?", tenant)
            .fetchone()[0]
            == 1
        )
