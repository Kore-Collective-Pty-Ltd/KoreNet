import importlib.util
import io
import json
from pathlib import Path
import sys
from unittest.mock import MagicMock
import hashlib
import os

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Scripts/migrations"))
SPEC = importlib.util.spec_from_file_location("koreid_foundation_runtime", ROOT / "Scripts/migrations/koreid_foundation_runtime.py")
runtime = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runtime)
HOST = "approved-test.database.windows.net"
CORRELATION = "4ae8e79d-cf28-443a-a7c6-180fb259d49d"
DSN = f"Driver={{ODBC Driver 18 for SQL Server}};Server=tcp:{HOST},1433;Database=identity;UID=test;PWD=secret;Encrypt=yes"


@pytest.mark.parametrize("dsn", [
    "Driver={ODBC Driver 18 for SQL Server};Server=tcp:localhost,1433;Database=identity;UID=test;PWD=secret;Encrypt=yes",
    f"Driver={{ODBC Driver 18 for SQL Server}};Server=tcp:{HOST},1433;Database=other;UID=test;PWD=secret;Encrypt=yes",
    f"Driver={{ODBC Driver 18 for SQL Server}};Server=tcp:{HOST},1433;Database=identity;UID=test;PWD=secret;Encrypt=no",
    f"Driver={{ODBC Driver 18 for SQL Server}};Server=tcp:{HOST},1433;Database=identity;UID=test;PWD=secret;Encrypt=yes;TrustServerCertificate=yes",
    f"Driver={{ODBC Driver 18 for SQL Server}};Server=tcp:{HOST},1444;Database=identity;UID=test;PWD=secret;Encrypt=yes",
    f"Server=tcp:{HOST},1433;Database=identity;PWD=secret;Encrypt=yes",
])
def test_connection_rejects_target_or_tls_drift(dsn):
    with pytest.raises(ValueError):
        runtime.connection_settings(dsn, HOST, "identity")


def test_connection_preserves_verified_target():
    settings = runtime.connection_settings(DSN, HOST, "identity")
    assert settings["server"] == f"tcp:{HOST},1433"
    assert settings["database"] == "identity"


@pytest.mark.parametrize("option", ["MultiSubnetFailover=yes", "ApplicationIntent=ReadOnly", "Workstation ID=node-7"])
def test_connection_rejects_options_not_forwarded_to_snapshot(option):
    with pytest.raises(ValueError, match="Unsupported"):
        runtime.connection_settings(f"{DSN};{option}", HOST, "identity")


@pytest.mark.parametrize("response", [{"allowed": False}, {"allowed": "true"}, {"allowed": 1}, {}, {"allowed": True, "extra": True}])
def test_authorization_handshake_fails_closed(monkeypatch, response):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(response) + "\n"))
    instance = runtime.MigrationRuntime({"execute": True}, CORRELATION)
    assert instance.authorize(instance.plan, CORRELATION) is False


def test_authorization_requires_matching_context(monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"allowed":true}\n'))
    instance = runtime.MigrationRuntime({"execute": True}, CORRELATION)
    with pytest.raises(PermissionError):
        instance.authorize({"execute": False}, CORRELATION)


def test_positive_authorization_handshake(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"allowed":true}\n'))
    instance = runtime.MigrationRuntime({"execute": True}, CORRELATION)
    assert instance.authorize(instance.plan, CORRELATION) is True
    assert json.loads(capsys.readouterr().out)["correlationId"] == CORRELATION


def snapshot_runtime(monkeypatch, tmp_path):
    monkeypatch.setenv("KORENET_SOVEREIGN_EVIDENCE_DIR", str(tmp_path.resolve()))
    monkeypatch.setenv("PGHOST", "unapproved-host")
    monkeypatch.setenv("PGOPTIONS", "unapproved-options")
    plan = {"execute": True, "expectedHost": HOST, "expectedDatabase": "identity"}
    instance = runtime.MigrationRuntime(plan, CORRELATION)
    instance.settings = runtime.connection_settings(DSN, HOST, "identity")
    instance.connection = MagicMock()
    cursor = instance.connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = (1,)
    cursor.fetchall.side_effect = [[("probe_table",)], [('[{"value": "before-export"}]',)]]
    return instance, cursor


def test_snapshot_verifies_archive_and_preserves_connection(monkeypatch, tmp_path):
    instance, cursor = snapshot_runtime(monkeypatch, tmp_path)
    receipt = instance.snapshot(instance.plan, CORRELATION)
    artifact = instance.snapshot_directory / "before.dump"
    assert receipt["verified"] is True
    assert receipt["verification"] == "archive-readable-and-hash-checked"
    assert receipt["sha256"] == hashlib.sha256(artifact.read_bytes()).hexdigest()
    archive = json.loads(artifact.read_bytes())
    assert archive["schemaExisted"] is True
    assert archive["tables"] == {"probe_table": [{"value": "before-export"}]}
    exported = [call.args[0] for call in cursor.execute.call_args_list]
    assert any("FOR JSON PATH" in statement for statement in exported)
    saved = json.loads((instance.snapshot_directory / "snapshot.json").read_text())
    assert saved == receipt


def test_snapshot_export_failure_never_writes_success_receipt(monkeypatch, tmp_path):
    instance, cursor = snapshot_runtime(monkeypatch, tmp_path)
    cursor.fetchall.side_effect = RuntimeError("export failed")
    with pytest.raises(RuntimeError):
        instance.snapshot(instance.plan, CORRELATION)
    assert not (instance.snapshot_directory / "snapshot.json").exists()


def test_snapshot_existing_artifact_is_never_overwritten(monkeypatch, tmp_path):
    instance, cursor = snapshot_runtime(monkeypatch, tmp_path)
    directory = tmp_path / f"koreid-foundation-{CORRELATION}"
    directory.mkdir()
    artifact = directory / "before.dump"
    artifact.write_bytes(b"existing-evidence")
    with pytest.raises(FileExistsError):
        instance.snapshot(instance.plan, CORRELATION)
    cursor.execute.assert_not_called()
    assert artifact.read_bytes() == b"existing-evidence"


@pytest.mark.skipif(not os.environ.get("KOREID_RUNTIME_LOCAL_TEST_DSN"), reason="Requires a disposable SQL Server fixture")
def test_real_snapshot_retains_exported_database_view(monkeypatch, tmp_path):
    import pyodbc

    dsn = os.environ["KOREID_RUNTIME_LOCAL_TEST_DSN"]
    settings = runtime.parse_odbc_dsn(dsn)
    assert "127.0.0.1" in settings["server"]
    assert settings["database"] == "koreid_runtime_test"
    monkeypatch.setenv("KORENET_SOVEREIGN_EVIDENCE_DIR", str(tmp_path.resolve()))
    setup = pyodbc.connect(dsn, autocommit=True)
    with setup.cursor() as cursor:
        cursor.execute("IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'koreid') EXEC (N'CREATE SCHEMA koreid')")
        cursor.execute("""
            IF OBJECT_ID(N'koreid.runtime_snapshot_probe', 'U') IS NULL
            CREATE TABLE koreid.runtime_snapshot_probe (value nvarchar(50) NOT NULL)
            """)
        cursor.execute("INSERT INTO koreid.runtime_snapshot_probe VALUES ('before-export')")
    setup.close()
    plan = {"execute": True, "expectedHost": "127.0.0.1", "expectedDatabase": "koreid_runtime_test"}
    instance = runtime.MigrationRuntime(plan, CORRELATION)
    instance.settings = settings
    instance.connection = pyodbc.connect(dsn, autocommit=False)
    instance.connection.cursor().execute("SET TRANSACTION ISOLATION LEVEL SNAPSHOT")
    try:
        receipt = instance.snapshot(plan, CORRELATION)
        archive = instance.snapshot_directory / "before.dump"
        assert receipt["verified"] is True
        assert receipt["sha256"] == hashlib.sha256(archive.read_bytes()).hexdigest()
        exported = json.loads(archive.read_bytes())
        rows = exported["tables"]["runtime_snapshot_probe"]
        assert rows == [{"value": "before-export"}]
        with setup.cursor() as cursor:
            cursor.execute("INSERT INTO koreid.runtime_snapshot_probe VALUES ('after-export')")
            cursor.execute("SELECT count(*) FROM koreid.runtime_snapshot_probe")
            assert cursor.fetchone() == (2,)
        assert all(row["value"] != "after-export" for row in rows)
    finally:
        instance.close()
        setup.close()
