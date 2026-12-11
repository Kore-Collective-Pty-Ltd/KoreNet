from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "Scripts" / "executor_azure_auth.py"
SPEC = importlib.util.spec_from_file_location("executor_azure_auth", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch, tmp_path):
    monkeypatch.setattr(MODULE, "_cli_signed_in", False)
    for name in (
        "GITHUB_ACTIONS",
        "AZURE_CLIENT_ID",
        "AZURE_TENANT_ID",
        "AZURE_FEDERATED_TOKEN_FILE",
        "AZURE_CONFIG_DIR",
    ):
        monkeypatch.delenv(name, raising=False)
    token_file = tmp_path / "token"
    token_file.write_text("federated-jwt\n", encoding="utf-8")
    return token_file


def pod_identity(monkeypatch, token_file):
    monkeypatch.setenv("AZURE_CLIENT_ID", "client")
    monkeypatch.setenv("AZURE_TENANT_ID", "tenant")
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", str(token_file))


def test_workflow_session_is_left_untouched(monkeypatch, fresh_state):
    pod_identity(monkeypatch, fresh_state)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(
        MODULE.subprocess, "run", lambda *a, **k: pytest.fail("no sign-in in workflow")
    )
    MODULE.ensure_cli_signed_in("az")
    assert MODULE.workload_identity_graph_token() is None


def test_pod_signs_cli_in_once_with_federated_token(monkeypatch, fresh_state):
    pod_identity(monkeypatch, fresh_state)
    calls = []

    class Done:
        returncode = 0
        stdout = stderr = ""

    monkeypatch.setattr(
        MODULE.subprocess, "run", lambda command, **_: calls.append(command) or Done()
    )
    MODULE.ensure_cli_signed_in("/usr/bin/az")
    MODULE.ensure_cli_signed_in("/usr/bin/az")
    assert len(calls) == 1
    command = calls[0]
    assert command[:3] == ["/usr/bin/az", "login", "--service-principal"]
    assert command[command.index("--federated-token") + 1] == "federated-jwt"
    assert command[command.index("--username") + 1] == "client"
    assert (
        MODULE.os.environ["AZURE_CONFIG_DIR"]
        .replace("\\", "/")
        .rsplit("/", 1)[-1]
        .startswith("korenet-az-")
    )


def test_failed_sign_in_fails_closed(monkeypatch, fresh_state):
    pod_identity(monkeypatch, fresh_state)

    class Failed:
        returncode = 1
        stdout = ""
        stderr = "AADSTS700016"

    monkeypatch.setattr(MODULE.subprocess, "run", lambda *a, **k: Failed())
    with pytest.raises(RuntimeError, match="AADSTS700016"):
        MODULE.ensure_cli_signed_in("az")
    assert MODULE._cli_signed_in is False


def test_operator_shell_without_pod_identity_is_a_no_op(monkeypatch):
    monkeypatch.setattr(
        MODULE.subprocess,
        "run",
        lambda *a, **k: pytest.fail("no sign-in without identity"),
    )
    MODULE.ensure_cli_signed_in("az")
    assert MODULE.workload_identity_graph_token() is None


def test_cli_session_directory_is_removed_at_exit(monkeypatch, fresh_state):
    pod_identity(monkeypatch, fresh_state)
    registered = []
    monkeypatch.setattr(
        MODULE.atexit, "register", lambda fn, *a, **k: registered.append((fn, a, k))
    )

    class Done:
        returncode = 0
        stdout = stderr = ""

    monkeypatch.setattr(MODULE.subprocess, "run", lambda *a, **k: Done())
    MODULE.ensure_cli_signed_in("az")
    config_dir = Path(MODULE.os.environ["AZURE_CONFIG_DIR"])
    assert config_dir.is_dir()
    fn, args, kwargs = registered[0]
    fn(*args, **kwargs)
    assert not config_dir.exists()
