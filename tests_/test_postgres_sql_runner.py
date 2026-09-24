import hashlib
import importlib.util
import json
import sys
import os
import shutil
import subprocess
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "postgres_sql_runner", ROOT / "infra/sql/migrate.py"
)
runner = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = runner
SPEC.loader.exec_module(runner)


def test_dry_run_parses_every_script_without_database_access(
    tmp_path, monkeypatch, capsys
):
    source = b"CREATE TABLE history (claim text); INSERT INTO history VALUES ('UNVERIFIED');\r\n"
    (tmp_path / "001.sql").write_bytes(source)
    connect = MagicMock(side_effect=AssertionError("must not connect"))
    monkeypatch.setattr(runner.psycopg2, "connect", connect)
    assert runner.main(["-p", str(tmp_path), "--expected-database", "test", "-d"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "PARSED_ONLY"
    assert report["scripts"][0]["sha256"] == hashlib.sha256(source).hexdigest()
    assert not report["dataParityVerified"]
    assert (tmp_path / "001.sql").read_bytes() == source
    connect.assert_not_called()


@pytest.mark.parametrize(
    "sql",
    [
        "CREATE TABLE t (id UNIQUEIDENTIFIER); GO",
        "BEGIN; CREATE TABLE t (id integer); COMMIT;",
        "COPY t FROM '/tmp/data.csv';",
        "-- placeholder only",
    ],
)
def test_invalid_or_independently_committing_scripts_fail_before_connect(
    tmp_path, monkeypatch, sql
):
    (tmp_path / "001.sql").write_text("CREATE TABLE valid (id integer);")
    (tmp_path / "002.sql").write_text(sql)
    connect = MagicMock()
    monkeypatch.setattr(runner.psycopg2, "connect", connect)
    assert runner.main(["-p", str(tmp_path), "--expected-database", "test"]) == 1
    connect.assert_not_called()


def test_legacy_seed_is_preserved_and_not_silently_skipped(monkeypatch):
    path = ROOT / "infra/sql/004_seed_data.sql"
    before = path.read_bytes()
    connect = MagicMock()
    monkeypatch.setattr(runner.psycopg2, "connect", connect)
    assert (
        runner.main(["-p", str(path.parent), "--expected-database", "test", "-d"]) == 1
    )
    assert path.read_bytes() == before
    connect.assert_not_called()


def test_empty_directory_fails(tmp_path):
    assert runner.main(["-p", str(tmp_path), "--expected-database", "test", "-d"]) == 1


def test_database_error_does_not_leak_connection_string(tmp_path, monkeypatch, capsys):
    (tmp_path / "001.sql").write_text("SELECT 1;")
    monkeypatch.setattr(
        runner.psycopg2, "connect", MagicMock(side_effect=RuntimeError("test-secret"))
    )
    assert runner.main(["-p", str(tmp_path), "--expected-database", "test"]) == 1
    output = capsys.readouterr()
    assert "test-secret" not in output.err + output.out
    assert json.loads(output.err)["status"] == "FAILED"


@pytest.mark.parametrize("entry_point", ["infra/sql/migrate.ps1", "koreops.ps1"])
def test_powershell_wrapper_propagates_dry_run_and_failure(tmp_path, entry_point):
    pwsh = shutil.which("pwsh")
    if not pwsh:
        pytest.skip("PowerShell not installed")
    command = [
        pwsh,
        "-NoProfile",
        "-File",
        str(ROOT / entry_point),
        "-MigrationPath",
        str(tmp_path),
        "-ExpectedDatabase",
        "test",
        "-PythonExecutable",
        sys.executable,
        "-DryRun",
    ]
    (tmp_path / "001.sql").write_text("CREATE TABLE preserved (id integer);")
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["status"] == "PARSED_ONLY"
    (tmp_path / "002.sql").write_text("BEGIN;")
    assert subprocess.run(command, capture_output=True).returncode == 1


@pytest.mark.parametrize("extra_file", ["run.py", "run.ps1", "nested/002.sql"])
def test_koreops_refuses_mixed_bundles_without_modifying_sources(tmp_path, extra_file):
    pwsh = shutil.which("pwsh")
    if not pwsh:
        pytest.skip("PowerShell not installed")
    (tmp_path / "001.sql").write_bytes(b"SELECT 1;\r\n")
    extra = tmp_path / extra_file
    extra.parent.mkdir(parents=True, exist_ok=True)
    extra.write_bytes(b"retained source")
    result = subprocess.run(
        [
            pwsh, "-NoProfile", "-File", str(ROOT / "koreops.ps1"),
            "-MigrationPath", str(tmp_path), "-ExpectedDatabase", "test",
            "-PythonExecutable", "must-not-be-invoked", "-DryRun",
        ],
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode != 0
    assert "Mixed or nested script bundles" in result.stderr
    assert extra.read_bytes() == b"retained source"
    assert (tmp_path / "001.sql").read_bytes() == b"SELECT 1;\r\n"


def test_koreops_requires_explicit_target_without_prompting():
    pwsh = shutil.which("pwsh")
    if not pwsh:
        pytest.skip("PowerShell not installed")
    result = subprocess.run(
        [pwsh, "-NoProfile", "-NonInteractive", "-File", str(ROOT / "koreops.ps1")],
        capture_output=True, text=True, timeout=15,
    )
    assert result.returncode != 0
    assert "Specify -MigrationPath and -ExpectedDatabase" in result.stderr


def test_bash_wrapper_propagates_dry_run_and_failure(tmp_path):
    bash = (
        r"C:\Program Files\Git\bin\bash.exe"
        if os.name == "nt"
        else shutil.which("bash")
    )
    if not bash or not Path(bash).exists():
        pytest.skip("Bash not installed")
    env = os.environ.copy()
    env["KORENET_MIGRATION_PYTHON"] = Path(sys.executable).as_posix()
    command = [
        bash,
        (ROOT / "infra/sql/migrate.sh").as_posix(),
        "-p",
        tmp_path.as_posix(),
        "--expected-database",
        "test",
        "-d",
    ]
    (tmp_path / "001.sql").write_text("CREATE TABLE preserved (id integer);")
    result = subprocess.run(command, capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["status"] == "PARSED_ONLY"
    (tmp_path / "002.sql").write_text("COMMIT;")
    assert subprocess.run(command, capture_output=True, env=env).returncode == 1
