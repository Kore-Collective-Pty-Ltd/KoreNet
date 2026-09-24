import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock
import hashlib
import os

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Scripts/migrations"))
SPEC = importlib.util.spec_from_file_location("koreid_foundation_runtime", ROOT / "Scripts/migrations/koreid_foundation_runtime.py")
runtime = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runtime)
HOST = "approved-test.postgres.database.azure.com"
CORRELATION = "4ae8e79d-cf28-443a-a7c6-180fb259d49d"


@pytest.mark.parametrize("dsn", [
    "host=localhost dbname=identity user=test sslmode=verify-full",
    f"host={HOST} dbname=other user=test sslmode=verify-full",
    f"host={HOST} dbname=identity user=test sslmode=require",
    f"host={HOST} hostaddr=127.0.0.1 dbname=identity user=test sslmode=verify-full",
    f"host={HOST} dbname=identity user=test sslmode=verify-full port=5433",
])
def test_connection_rejects_target_or_tls_drift(dsn):
    with pytest.raises(ValueError):
        runtime.connection_settings(dsn, HOST, "identity")


def test_connection_preserves_verified_target():
    settings = runtime.connection_settings(f"host={HOST} dbname=identity user=test sslmode=verify-full", HOST, "identity")
    assert settings["host"] == HOST
    assert settings["sslmode"] == "verify-full"


@pytest.mark.parametrize("option", ["target_session_attrs=read-write", "application_name=alternate", "sslcrl=/tmp/revocations.pem"])
def test_connection_rejects_options_not_forwarded_to_snapshot(option):
    with pytest.raises(ValueError, match="Unsupported"):
        runtime.connection_settings(
            f"host={HOST} dbname=identity user=test sslmode=verify-full {option}", HOST, "identity"
        )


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
    instance.settings = runtime.connection_settings(
        f"host={HOST} dbname=identity user=test sslmode=verify-full sslrootcert=/approved/root.pem",
        HOST, "identity",
    )
    instance.connection = MagicMock()
    instance.connection.cursor.return_value.__enter__.return_value.fetchone.return_value = ("0001-1", True)
    return instance


def test_snapshot_verifies_archive_and_preserves_connection(monkeypatch, tmp_path):
    instance = snapshot_runtime(monkeypatch, tmp_path)
    calls = []

    def command(arguments, **kwargs):
        calls.append((arguments, kwargs))
        if arguments[0] == "pg_dump":
            Path(arguments[arguments.index("--file") + 1]).write_bytes(b"synthetic-archive-for-contract-test")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(runtime.subprocess, "run", command)
    receipt = instance.snapshot(instance.plan, CORRELATION)
    assert receipt["verified"] is True
    assert receipt["verification"] == "archive-readable-and-hash-checked"
    assert receipt["sha256"] == hashlib.sha256(b"synthetic-archive-for-contract-test").hexdigest()
    assert len(calls) == 3
    assert calls[0][0][-2:] == ["--schema", "koreid"]
    assert "--snapshot" in calls[0][0]
    assert calls[1][0][1] == "--list"
    assert calls[2][0][1:3] == ["--file", runtime.os.devnull]
    for _, kwargs in calls:
        assert kwargs["env"]["PGHOST"] == HOST
        assert kwargs["env"]["PGDATABASE"] == "identity"
        assert kwargs["env"]["PGSSLMODE"] == "verify-full"
        assert kwargs["env"]["PGSSLROOTCERT"] == "/approved/root.pem"
        assert "PGOPTIONS" not in kwargs["env"]
        assert kwargs["timeout"] <= 120
    saved = json.loads((instance.snapshot_directory / "snapshot.json").read_text())
    assert saved == receipt


@pytest.mark.parametrize("failing_command", [0, 1, 2])
def test_snapshot_command_failure_never_writes_success_receipt(monkeypatch, tmp_path, failing_command):
    instance = snapshot_runtime(monkeypatch, tmp_path)
    calls = []

    def command(arguments, **kwargs):
        index = len(calls)
        calls.append(arguments)
        if arguments[0] == "pg_dump":
            Path(arguments[arguments.index("--file") + 1]).write_bytes(b"test-archive")
        return SimpleNamespace(returncode=1 if index == failing_command else 0)

    monkeypatch.setattr(runtime.subprocess, "run", command)
    with pytest.raises(RuntimeError):
        instance.snapshot(instance.plan, CORRELATION)
    assert len(calls) == failing_command + 1
    assert not (instance.snapshot_directory / "snapshot.json").exists()


def test_snapshot_rejects_empty_dump(monkeypatch, tmp_path):
    instance = snapshot_runtime(monkeypatch, tmp_path)
    runner = MagicMock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(runtime.subprocess, "run", runner)
    with pytest.raises(RuntimeError, match="snapshot failed"):
        instance.snapshot(instance.plan, CORRELATION)
    runner.assert_called_once()
    assert not (instance.snapshot_directory / "snapshot.json").exists()


def test_snapshot_existing_artifact_is_never_overwritten(monkeypatch, tmp_path):
    instance = snapshot_runtime(monkeypatch, tmp_path)
    directory = tmp_path / f"koreid-foundation-{CORRELATION}"
    directory.mkdir()
    artifact = directory / "before.dump"
    artifact.write_bytes(b"existing-evidence")
    runner = MagicMock()
    monkeypatch.setattr(runtime.subprocess, "run", runner)
    with pytest.raises(FileExistsError):
        instance.snapshot(instance.plan, CORRELATION)
    runner.assert_not_called()
    assert artifact.read_bytes() == b"existing-evidence"


@pytest.mark.skipif(not os.environ.get("KOREID_RUNTIME_LOCAL_TEST_DSN"), reason="Requires disposable PostgreSQL and pg_dump/pg_restore clients")
def test_real_snapshot_retains_exported_database_view(monkeypatch, tmp_path):
    dsn = os.environ["KOREID_RUNTIME_LOCAL_TEST_DSN"]
    settings = runtime.parse_dsn(dsn)
    assert settings["host"] == "127.0.0.1"
    assert settings["dbname"] == "koreid_runtime_test"
    monkeypatch.setenv("KORENET_SOVEREIGN_EVIDENCE_DIR", str(tmp_path.resolve()))
    with runtime.psycopg2.connect(dsn) as connection, connection.cursor() as cursor:
        cursor.execute("CREATE SCHEMA IF NOT EXISTS koreid")
        cursor.execute("CREATE TABLE koreid.runtime_snapshot_probe (value text NOT NULL)")
        cursor.execute("INSERT INTO koreid.runtime_snapshot_probe VALUES ('before-export')")
    plan = {"execute": True, "expectedHost": "127.0.0.1", "expectedDatabase": "koreid_runtime_test"}
    instance = runtime.MigrationRuntime(plan, CORRELATION)
    instance.settings = settings
    instance.connection = runtime.psycopg2.connect(dsn)
    real_run = runtime.subprocess.run

    def run(arguments, **kwargs):
        if arguments[0] == "pg_dump":
            with runtime.psycopg2.connect(dsn) as connection, connection.cursor() as cursor:
                cursor.execute("INSERT INTO koreid.runtime_snapshot_probe VALUES ('after-export')")
        return real_run(arguments, **kwargs)

    monkeypatch.setattr(runtime.subprocess, "run", run)
    try:
        receipt = instance.snapshot(plan, CORRELATION)
        archive = instance.snapshot_directory / "before.dump"
        assert receipt["verified"] is True
        assert receipt["sha256"] == hashlib.sha256(archive.read_bytes()).hexdigest()
        restored = real_run(["pg_restore", "--data-only", "--file", "-", str(archive)],
                            capture_output=True, timeout=30, check=True)
        assert b"before-export" in restored.stdout
        assert b"after-export" not in restored.stdout
        with runtime.psycopg2.connect(dsn) as connection, connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM koreid.runtime_snapshot_probe")
            assert cursor.fetchone() == (2,)
    finally:
        instance.close()