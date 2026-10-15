import os
import runpy
import shutil
import subprocess
import venv
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
CASES = [
    ("Check formatting (black)", ["--check", "--"]),
    ("Check import order (isort)", ["--check-only", "--profile", "black", "--"]),
]


def run_step(tmp_path, name, *, empty=False, git_exit=0, lint_exit=0):
    bash = (
        "C:/Program Files/Git/bin/bash.exe" if os.name == "nt" else shutil.which("bash")
    )
    if not bash or not Path(bash).is_file():
        pytest.skip("Bash is required to exercise Linux CI steps")
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    step = next(
        item for item in workflow["jobs"]["test"]["steps"] if item["name"] == name
    )
    assert step["shell"] == "bash"
    capture = tmp_path / "arguments.bin"
    git_capture = tmp_path / "git-arguments.bin"
    environment = {
        **os.environ,
        "BASE_REF": "main",
        "CAPTURE_FILE": capture.as_posix(),
        "GIT_CAPTURE_FILE": git_capture.as_posix(),
        "EMPTY_CHANGES": "1" if empty else "0",
        "GIT_EXIT": str(git_exit),
        "LINTER_EXIT": str(lint_exit),
    }
    setup = r"""
git() {
  printf '%s\0' "$@" > "$GIT_CAPTURE_FILE"
  if [ "$GIT_EXIT" != 0 ]; then return "$GIT_EXIT"; fi
  if [ "$EMPTY_CHANGES" = 0 ]; then
    printf '%s\0' 'korenet_autonomous_final (1)/korenet/tests/test_all.py' '-option.py' $'line\nbreak.py'
  fi
}
capture_lint() {
  printf '%s\0' "$@" > "$CAPTURE_FILE"
  return "$LINTER_EXIT"
}
black() { capture_lint "$@"; }
isort() { capture_lint "$@"; }
"""
    result = subprocess.run(
        [bash, "--noprofile", "--norc", "-c", setup + step["run"]],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    return result, capture, git_capture


@pytest.mark.parametrize("name,options", CASES)
def test_lint_preserves_each_changed_path_as_one_argument(tmp_path, name, options):
    result, capture, git_capture = run_step(tmp_path, name)
    assert result.returncode == 0, result.stderr
    assert capture.read_bytes().decode().split("\0")[:-1] == options + [
        "korenet_autonomous_final (1)/korenet/tests/test_all.py",
        "-option.py",
        "line\nbreak.py",
    ]
    assert git_capture.read_bytes().decode().split("\0")[:-1] == [
        "diff",
        "--name-only",
        "--diff-filter=ACMRTUXB",
        "-z",
        "origin/main...HEAD",
        "--",
        "*.py",
    ]


@pytest.mark.parametrize("name,options", CASES)
def test_no_python_changes_skips_linter(tmp_path, name, options):
    result, capture, _ = run_step(tmp_path, name, empty=True)
    assert result.returncode == 0, result.stderr
    assert not capture.exists()


@pytest.mark.parametrize("name,options", CASES)
def test_git_failure_is_not_reported_as_no_changes(tmp_path, name, options):
    result, capture, _ = run_step(tmp_path, name, git_exit=17)
    assert result.returncode == 17
    assert not capture.exists()
    assert "No Python files changed" not in result.stdout


@pytest.mark.parametrize("name,options", CASES)
def test_linter_failure_preserves_exit_status(tmp_path, name, options):
    result, capture, _ = run_step(tmp_path, name, lint_exit=3)
    assert result.returncode == 3
    assert capture.exists()


def test_sql_runner_dependencies_are_required_before_collection():
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    step = next(
        item
        for item in workflow["jobs"]["test"]["steps"]
        if item["name"] == "Run tests"
    )
    command = "pip install -r infra/sql/requirements.txt"
    assert command in step["run"].splitlines()
    assert step["run"].index(command) < step["run"].index("pytest --collect-only")


@pytest.mark.parametrize("install_fails", [False, True])
def test_executor_python_install_is_isolated_and_fail_closed(
    tmp_path, monkeypatch, install_fails
):
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/runbook-executor-ci.yml").read_text(encoding="utf-8")
    )
    step = next(
        item
        for item in workflow["jobs"]["verify"]["steps"]
        if item.get("name") == "Install Python test dependencies"
    )
    assert step["shell"] == "python"
    assert not step.get("continue-on-error")
    script = tmp_path / "install.py"
    script.write_text(step["run"], encoding="utf-8")
    github_path = tmp_path / "github-path"
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("GITHUB_PATH", str(github_path))
    builder = Mock()
    factory = Mock(return_value=builder)
    install = Mock()
    monkeypatch.setattr(venv, "EnvBuilder", factory)
    monkeypatch.setattr(subprocess, "run", install)
    if install_fails:
        install.side_effect = subprocess.CalledProcessError(7, "pip")
        with pytest.raises(subprocess.CalledProcessError):
            runpy.run_path(str(script))
        assert not github_path.exists()
    else:
        runpy.run_path(str(script))
    factory.assert_called_once_with(with_pip=True, system_site_packages=False)
    environment = builder.create.call_args.args[0]
    assert environment.parent == tmp_path
    assert environment.name.startswith("executor-python-")
    executable_dir = environment / ("Scripts" if os.name == "nt" else "bin")
    python = executable_dir / ("python.exe" if os.name == "nt" else "python")
    install.assert_called_once_with(
        [
            str(python),
            "-m",
            "pip",
            "install",
            "pytest==8.3.5",
            "PyYAML==6.0.2",
            "cryptography==50.0.1",
            "requests==2.32.5",
            "azure-identity==1.19.0",
        ],
        check=True,
    )
    if not install_fails:
        assert github_path.read_text(encoding="utf-8").splitlines() == [
            str(executable_dir)
        ]


def test_ledger_ci_runs_both_suites_without_suppressing_failures():
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    job = workflow["jobs"]["korebank-ledger-tests"]
    assert job["runs-on"] == ["self-hosted", "linux", "x64"]
    assert job["permissions"] == {"contents": "read"}
    assert job["env"] == {
        "KORENET_SQL_CONNECTION_STRING": "",
        "SERVICE_BUS_NAMESPACE_FQDN": "",
    }
    assert job["defaults"]["run"]["working-directory"] == "services/korebank-ledger"
    assert not job.get("continue-on-error")
    assert "if" not in job
    commands = [step["run"] for step in job["steps"] if "run" in step]
    assert "-m venv" in commands[0]
    assert (
        "-m pip install -r requirements.txt pytest==8.3.4 httpx==0.28.1" in commands[0]
    )
    assert (
        "-m pytest -c /dev/null --noconftest test_korebank.py test_api.py -q"
        in commands[1]
    )
    for step in job["steps"]:
        assert not step.get("continue-on-error")
        assert "if" not in step
        assert "|| true" not in step.get("run", "")
