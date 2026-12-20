"""Tests for secret alias sync, router bootstrap, and LICK env resolution."""

from __future__ import annotations

import base64
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("mode", ["missing", "success", "false", "exception"])
def test_managed_redis_verification_is_required_and_redacted(tmp_path, mode):
    script = (
        Path(__file__).resolve().parents[1]
        / "Scripts"
        / "sync_korenet_managed_service_secrets.sh"
    )
    text = script.read_text(encoding="utf-8")
    verifier = tmp_path / "verify.py"
    verifier.write_text(
        text.split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0], encoding="utf-8"
    )
    bootstrap = """
import os, runpy, sys, types
mode, verifier = sys.argv[1:]
class FakeRedis:
    def __init__(self, **kwargs):
        assert kwargs['ssl'] is True
        assert kwargs['ssl_cert_reqs'] == 'required'
        assert kwargs['ssl_check_hostname'] is True
        assert kwargs['socket_connect_timeout'] == 10
        assert kwargs['socket_timeout'] == 10
        assert kwargs['password'] == 'synthetic-sensitive-marker'
    def __enter__(self):
        return self
    def __exit__(self, *arguments):
        return False
    def ping(self):
        if mode == 'exception':
            raise RuntimeError('synthetic-sensitive-marker')
        return mode == 'success'
sys.modules['redis'] = None if mode == 'missing' else types.SimpleNamespace(Redis=FakeRedis)
os.environ['KORENET_REDIS_VERIFY_PASSWORD'] = 'synthetic-sensitive-marker'
sys.argv = [verifier, 'cache.example.invalid', '6380', 'synthetic-sensitive-marker']
runpy.run_path(verifier, run_name='__main__')
"""
    result = subprocess.run(
        [sys.executable, "-c", bootstrap, mode, str(verifier)],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert (result.returncode == 0) == (mode == "success"), result.stderr
    assert "synthetic-sensitive-marker" not in result.stdout + result.stderr


def test_managed_redis_verifier_dependency_preflight():
    script = (
        Path(__file__).resolve().parents[1]
        / "Scripts"
        / "sync_korenet_managed_service_secrets.sh"
    )
    text = script.read_text(encoding="utf-8")
    assert text.index("require python3") < text.index('KV_REDIS_CONN="$(fetch')
    assert 'python3 - "$REDIS_HOST" "$REDIS_PORT" "$KV_REDIS_PW"' not in text


@pytest.mark.parametrize("failure", ["dependency", "verification", "none"])
def test_managed_sync_stops_before_writes_and_redacts_dry_run(tmp_path, failure):
    git_bash = Path("C:/Program Files/Git/bin/bash.exe")
    bash = (
        str(git_bash)
        if os.name == "nt" and git_bash.is_file()
        else shutil.which("bash")
    )
    if not bash:
        pytest.skip("Bash is required for the managed sync integration test")
    script = (
        Path(__file__).resolve().parents[1]
        / "Scripts"
        / "sync_korenet_managed_service_secrets.sh"
    )
    environment = dict(
        os.environ,
        TEST_FAILURE=failure,
        DRY_RUN="1",
        NAMESPACES="synthetic-target",
        TEST_FETCH_MARKER=(tmp_path / "fetched").as_posix(),
        TEST_CLUSTER_MARKER=(tmp_path / "cluster-read").as_posix(),
    )
    wrapper = """
az() { touch "$TEST_FETCH_MARKER"; printf '%s' 'synthetic-sensitive-marker'; }
python3() {
    if [ "$1" = '-c' ]; then
        [ "$TEST_FAILURE" != 'dependency' ]
    else
        cat >/dev/null
        [ "$TEST_FAILURE" != 'verification' ]
    fi
}
kubectl() {
    touch "$TEST_CLUSTER_MARKER"
    case "$1 $2" in
        'get namespace'|'get pod') return 0 ;;
        *) echo 'Unexpected cluster operation' >&2; return 99 ;;
    esac
}
source "$1"
"""
    result = subprocess.run(
        [bash, "-c", wrapper, "offline-managed-sync", script.as_posix()],
        env=environment,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert (result.returncode == 0) == (failure == "none"), result.stderr
    assert "synthetic-sensitive-marker" not in result.stdout + result.stderr
    assert (tmp_path / "fetched").exists() == (failure != "dependency")
    assert (tmp_path / "cluster-read").exists() == (failure == "none")
    if failure == "none":
        assert "REDIS_CONNECTION_STRING" in result.stdout


@pytest.mark.parametrize("from_file", [False, True])
@pytest.mark.parametrize("replicate", [False, True])
@pytest.mark.parametrize("existing_state", ["present", "absent", "export-fails"])
def test_merge_korenet_secret_replacements_win(
    tmp_path, from_file, replicate, existing_state
):
    git_bash = Path("C:/Program Files/Git/bin/bash.exe")
    bash = (
        str(git_bash)
        if os.name == "nt" and git_bash.is_file()
        else shutil.which("bash")
    )
    if not bash:
        pytest.skip("Bash is required for the secret merge integration test")
    script = (
        Path(__file__).resolve().parents[1]
        / "Scripts"
        / "deploy"
        / "merge-korenet-secret.sh"
    )
    existing = {
        "REDIS_CONNECTION_STRING": "synthetic-old",
        "KEEP": "synthetic-retained",
    }
    environment = dict(
        os.environ,
        TMPDIR=tmp_path.as_posix(),
        TEST_PYTHON=Path(sys.executable).as_posix(),
    )
    environment["TEST_EXISTING"] = json.dumps(
        {
            "data": {
                key: base64.b64encode(value.encode()).decode()
                for key, value in existing.items()
            }
        }
    )
    environment["TEST_EXISTING_STATE"] = existing_state
    environment["TEST_APPLY_MARKER"] = (tmp_path / "applied").as_posix()
    environment[
        "TEST_KUBECTL"
    ] = """
import base64, json, os, pathlib, sys
arguments = sys.argv[1:]
if arguments[:2] == ['get', 'secret']:
    if os.environ['TEST_EXISTING_STATE'] == 'absent':
        raise SystemExit(1)
    if os.environ['TEST_EXISTING_STATE'] == 'export-fails' and '-o' in arguments:
        raise SystemExit(1)
    print(os.environ['TEST_EXISTING'])
elif arguments[:3] == ['create', 'secret', 'generic']:
    directory = next(argument.split('=', 1)[1] for argument in arguments if argument.startswith('--from-file='))
    print(json.dumps({'data': {entry.name: base64.b64encode(entry.read_bytes()).decode()
                              for entry in pathlib.Path(directory).iterdir()}}))
elif arguments == ['apply', '-f', '-']:
    pathlib.Path(os.environ['TEST_APPLY_MARKER']).touch()
    print(json.dumps(json.load(sys.stdin)))
else:
    raise SystemExit('Unexpected mocked kubectl call')
"""
    wrapper = """kubectl() { "$TEST_PYTHON" -c "$TEST_KUBECTL" "$@"; }
python3() { "$TEST_PYTHON" "$@"; }
source "$1" "${@:2}"
"""
    arguments = [
        bash,
        "-c",
        wrapper,
        "offline-merge-test",
        script.as_posix(),
        "test-target",
    ]
    if replicate:
        arguments.extend(["--replicate-from", "test-source"])
    if from_file:
        replacement = tmp_path / "replacement.txt"
        replacement.write_text("synthetic-new", encoding="utf-8")
        arguments.extend(
            ["--from-file", f"REDIS_CONNECTION_STRING={replacement.as_posix()}"]
        )
    else:
        arguments.append("REDIS_CONNECTION_STRING=synthetic-new")
    arguments.append("ADDED=synthetic-added")
    result = subprocess.run(
        arguments, env=environment, capture_output=True, text=True, timeout=20
    )
    if existing_state == "export-fails":
        assert result.returncode != 0
        assert not (tmp_path / "applied").exists()
        return
    assert result.returncode == 0, result.stderr
    merged = {
        key: base64.b64decode(value).decode()
        for key, value in json.loads(result.stdout)["data"].items()
    }
    expected = {"REDIS_CONNECTION_STRING": "synthetic-new", "ADDED": "synthetic-added"}
    if existing_state == "present":
        expected["KEEP"] = "synthetic-retained"
    assert merged == expected


def test_managed_secret_sync_script_exports_canonical_aliases():
    script = (
        Path(__file__).resolve().parents[1]
        / "Scripts"
        / "sync_korenet_managed_service_secrets.sh"
    )
    text = script.read_text(encoding="utf-8")
    for key in (
        "KORENET_SQL_CONNECTION_STRING",
        "ConnectionStrings__FabricDb",
        "DATABASE_CONNECTION_STRING",
        "REDIS_CONNECTION_STRING",
        "KORENET_REDIS_URL",
        "SERVICE_BUS_CONNECTION_STRING",
        "KORE_LICK_HMAC_KEY",
        "JWT__SecretKey",
        "azure-servicebus-connection-string",
        "storage-connection-string",
        "jwt-secret-key",
        "encryption-key",
        "merge-korenet-secret.sh",
    ):
        assert key in text


def test_managed_secret_sync_does_not_export_retired_database_alias():
    script = (
        Path(__file__).resolve().parents[1]
        / "Scripts"
        / "sync_korenet_managed_service_secrets.sh"
    )
    text = script.read_text(encoding="utf-8")
    assert "KORENET_" + "PG_CONNECTION_STRING" not in text


def test_merge_korenet_secret_script_exists():
    path = (
        Path(__file__).resolve().parents[1]
        / "Scripts"
        / "deploy"
        / "merge-korenet-secret.sh"
    )
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "Existing secret data is exported first" in text
    assert "preserved" in text.lower() or "preserving" in text.lower()


def test_escrow_endpoints_loads_without_import_time_lick_key(monkeypatch):
    monkeypatch.delenv("KORE_LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("UNIVERSAL_LICK_HMAC_KEY", raising=False)
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")

    path = (
        Path(__file__).resolve().parents[1] / "api" / "fastapi" / "escrow_endpoints.py"
    )
    spec = importlib.util.spec_from_file_location("escrow_endpoints_test", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.router is not None


def test_lick_env_reads_universal_alias(monkeypatch):
    monkeypatch.setenv("UNIVERSAL_LICK_HMAC_KEY", "test-lick-key")
    monkeypatch.delenv("KORE_LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("LICK_HMAC_KEY", raising=False)

    path = Path(__file__).resolve().parents[1] / "api" / "fastapi" / "lick_env.py"
    spec = importlib.util.spec_from_file_location("lick_env_test", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.lick_key_string() == "test-lick-key"


def test_router_bootstrap_registers_citidirect_first():
    bootstrap = (
        Path(__file__).resolve().parents[1] / "api" / "fastapi" / "router_bootstrap.py"
    )
    text = bootstrap.read_text(encoding="utf-8")
    citi_idx = text.index("citidirect_uetr_endpoints")
    sovereign_idx = text.index("sovereign_stack_live_proxy")
    assert citi_idx < sovereign_idx
