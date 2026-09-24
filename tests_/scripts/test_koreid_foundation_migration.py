import hashlib
import importlib.util
import os
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("koreid_foundation_migration", ROOT / "Scripts/migrations/koreid_foundation_migration.py")
migration = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(migration)
CORRELATION = "4ae8e79d-cf28-443a-a7c6-180fb259d49d"


def parameters():
    return {
        "tenantId": migration.TENANT_ID,
        "expectedHost": "approved-test.postgres.database.azure.com",
        "expectedDatabase": "koreid_test",
        "migrationHashes": {name: hashlib.sha256((ROOT / "Fabric.Data/Migrations" / name).read_bytes()).hexdigest() for name in migration.MIGRATIONS},
        "executionIntentObject": {
            "runbookId": migration.RUNBOOK_ID, "requestedAction": "MIGRATE_KOREID_FOUNDATION",
            "movesMoney": False, "financialExecution": False,
        },
    }


def dependencies():
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.autocommit = False
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.side_effect = [("koreid_test", True), (True, True, True, True)]
    connect = MagicMock(return_value=connection)
    authorize = MagicMock(return_value=True)
    snapshot = MagicMock(return_value={
        "verified": True, "database": "koreid_test", "host": "approved-test.postgres.database.azure.com",
        "correlationId": CORRELATION, "sha256": "a" * 64, "artifactUri": "test://snapshot",
    })
    return connection, cursor, {"connect": connect, "authorize": authorize, "snapshot": snapshot}


def test_dry_run_has_no_external_effects():
    _, _, deps = dependencies()
    result = migration.migrate(parameters(), CORRELATION, ROOT, **deps)
    assert result["status"] == "PLANNED"
    assert result["executed"] is False
    for dependency in deps.values():
        dependency.assert_not_called()


@pytest.mark.parametrize("field,value", [
    ("execute", "true"), ("tenantId", "other"), ("expectedHost", "localhost"),
    ("expectedDatabase", "db; DROP TABLE x"), ("unexpected", True),
    ("migrationHashes", {}), ("executionIntentObject", {}),
])
def test_invalid_plan_rejected_before_connections(field, value):
    _, _, deps = dependencies()
    plan = {**parameters(), field: value}
    with pytest.raises(ValueError):
        migration.migrate(plan, CORRELATION, ROOT, **deps)
    deps["connect"].assert_not_called()


def test_hash_mismatch_rejected():
    plan = parameters()
    plan["migrationHashes"][migration.MIGRATIONS[0]] = "0" * 64
    with pytest.raises(ValueError, match="digest mismatch"):
        migration.validate_plan(plan, ROOT)


def test_authorization_failure_prevents_database_access():
    _, _, deps = dependencies()
    deps["authorize"].side_effect = PermissionError("preflight denied")
    with pytest.raises(PermissionError):
        migration.migrate({**parameters(), "execute": True}, CORRELATION, ROOT, **deps)
    deps["connect"].assert_not_called()


def test_verified_snapshot_and_second_preflight_precede_migrations():
    connection, cursor, deps = dependencies()
    result = migration.migrate({**parameters(), "execute": True}, CORRELATION, ROOT, **deps)
    assert result["executed"] is True
    assert deps["authorize"].call_count == 2
    deps["snapshot"].assert_called_once()
    assert cursor.execute.call_args.args[1][0] == CORRELATION
    connection.__exit__.assert_called_once_with(None, None, None)


@pytest.mark.parametrize("snapshot_field,value", [("verified", False), ("database", "other"), ("sha256", "bad"), ("correlationId", "other")])
def test_bad_snapshot_rolls_back_before_ddl(snapshot_field, value):
    connection, cursor, deps = dependencies()
    deps["snapshot"].return_value[snapshot_field] = value
    with pytest.raises(ValueError, match="snapshot"):
        migration.migrate({**parameters(), "execute": True}, CORRELATION, ROOT, **deps)
    assert not any("CREATE" in call.args[0] for call in cursor.execute.call_args_list)
    assert connection.__exit__.call_args.args[0] is ValueError


def test_postcondition_failure_rolls_back_without_receipt():
    connection, cursor, deps = dependencies()
    cursor.fetchone.side_effect = [("koreid_test", True), (True, True, False, True)]
    with pytest.raises(ValueError, match="postconditions"):
        migration.migrate({**parameters(), "execute": True}, CORRELATION, ROOT, **deps)
    assert not any("foundation_migration_receipts" in call.args[0] for call in cursor.execute.call_args_list)
    assert connection.__exit__.call_args.args[0] is ValueError


@pytest.mark.parametrize("verdict", [False, None, "true", 1])
def test_only_explicit_authorization_permits_connection(verdict):
    _, _, deps = dependencies()
    deps["authorize"].return_value = verdict
    with pytest.raises(PermissionError):
        migration.migrate({**parameters(), "execute": True}, CORRELATION, ROOT, **deps)
    deps["connect"].assert_not_called()


def test_second_preflight_denial_prevents_ddl():
    connection, cursor, deps = dependencies()
    deps["authorize"].side_effect = [True, False]
    with pytest.raises(PermissionError):
        migration.migrate({**parameters(), "execute": True}, CORRELATION, ROOT, **deps)
    assert not any("CREATE" in call.args[0] for call in cursor.execute.call_args_list)
    assert connection.__exit__.call_args.args[0] is PermissionError


def test_numeric_false_does_not_satisfy_financial_intent():
    plan = parameters()
    plan["executionIntentObject"]["movesMoney"] = 0
    with pytest.raises(ValueError, match="intent"):
        migration.validate_plan(plan, ROOT)


@pytest.mark.skipif(not os.environ.get("KOREID_MIGRATION_LOCAL_TEST_DSN"), reason="Requires a disposable loopback PostgreSQL fixture")
def test_real_postgres_schema_receipt_and_ddl_rollback(tmp_path):
    import psycopg2
    from psycopg2.extensions import parse_dsn

    dsn = os.environ["KOREID_MIGRATION_LOCAL_TEST_DSN"]
    settings = parse_dsn(dsn)
    assert settings["host"] == "127.0.0.1"
    assert settings["dbname"] == "koreid_migration_test"
    plan = {**parameters(), "execute": True, "expectedDatabase": "koreid_migration_test"}
    _, _, deps = dependencies()
    deps["connect"] = lambda _host, _database: psycopg2.connect(dsn)
    deps["snapshot"].return_value["database"] = "koreid_migration_test"
    correlation = str(uuid4())
    deps["snapshot"].return_value["correlationId"] = correlation
    result = migration.migrate(plan, correlation, ROOT, **deps)
    assert result["status"] == "COMPLETED"
    with psycopg2.connect(dsn) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT receipt ->> 'status' FROM koreid.foundation_migration_receipts WHERE correlation_id = %s", (correlation,))
        assert cursor.fetchone() == ("COMPLETED",)
    migration_dir = tmp_path / "Fabric.Data/Migrations"
    migration_dir.mkdir(parents=True)
    for name in migration.MIGRATIONS:
        contents = (ROOT / "Fabric.Data/Migrations" / name).read_bytes()
        if name == migration.MIGRATIONS[-1]:
            contents += b"\nCREATE TABLE koreid.rollback_probe (id integer); SELECT 1 / 0;\n"
        (migration_dir / name).write_bytes(contents)
        plan["migrationHashes"][name] = hashlib.sha256(contents).hexdigest()
    failed_correlation = str(uuid4())
    deps["snapshot"].return_value["correlationId"] = failed_correlation
    with pytest.raises(psycopg2.errors.DivisionByZero):
        migration.migrate(plan, failed_correlation, tmp_path, **deps)
    with psycopg2.connect(dsn) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT to_regclass('koreid.rollback_probe')")
        assert cursor.fetchone() == (None,)
        cursor.execute("SELECT count(*) FROM koreid.foundation_migration_receipts WHERE correlation_id = %s", (failed_correlation,))
        assert cursor.fetchone() == (0,)