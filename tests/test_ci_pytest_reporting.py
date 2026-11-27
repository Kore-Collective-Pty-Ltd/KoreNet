from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module", params=["ci.yml", "korenet-api-deploy.yml"])
def workflow(request):
    return yaml.safe_load(
        (ROOT / ".github/workflows" / request.param).read_text(encoding="utf-8")
    )


def test_ci_retains_timeout_and_ratchet_with_stall_diagnostics(workflow):
    commands = [
        step["run"]
        for job in workflow["jobs"].values()
        for step in job.get("steps", [])
        if re.search(
            r"timeout(?:\s+-k\s+\d+)?\s+\d+m\s+pytest", step.get("run", "")
        )
    ]
    assert len(commands) == 1
    assert re.search(
        r"timeout(?:\s+-k\s+\d+)?\s+\d+m\s+pytest(?:\s+-v)?\s+-rfE"
        r"(?:\s+--tb=no\s+--disable-warnings)?\s+-o\s+faulthandler_timeout=300",
        commands[0],
    )
    assert (
        "python Scripts/check_test_ratchet.py tests/known-failures.txt "
        "--report pytest-report.txt"
    ) in commands[0]


@pytest.fixture(scope="module")
def report_command(workflow):
    commands = [
        line.strip()
        for job in workflow["jobs"].values()
        for step in job.get("steps", [])
        for line in step.get("run", "").splitlines()
        if "PYTEST_EXIT=" in line and ">> pytest-report.txt" in line
    ]
    assert len(commands) == 1
    return commands[0]


@pytest.fixture(scope="module")
def bash():
    if os.name == "nt":
        git = shutil.which("git")
        if git:
            candidate = Path(git).resolve().parents[1] / "bin" / "bash.exe"
            if candidate.is_file():
                return str(candidate)
    executable = shutil.which("bash")
    assert executable, "Bash is required to validate the CI report command"
    return executable


@pytest.fixture(scope="module")
def ratchet():
    spec = importlib.util.spec_from_file_location(
        "ci_reporting_ratchet", ROOT / "Scripts/check_test_ratchet.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("exit_status", [0, 1, 2, 3, 5, 124, 137])
@pytest.mark.parametrize("progress", ["....", "....\n"])
def test_exit_marker_is_separate_and_incomplete_runs_fail(
    tmp_path, monkeypatch, capsys, bash, report_command, ratchet, exit_status, progress
):
    report = tmp_path / "pytest-report.txt"
    report.write_text(progress, encoding="utf-8")
    subprocess.run(
        [bash, "-c", report_command],
        cwd=tmp_path,
        env={**os.environ, "pytest_status": str(exit_status)},
        check=True,
        capture_output=True,
        text=True,
    )
    lines = report.read_text(encoding="utf-8").splitlines()
    assert lines[-1] == f"PYTEST_EXIT={exit_status}"
    assert ratchet.completion_status(lines) == exit_status

    baseline = tmp_path / "known-failures.txt"
    baseline.write_text("", encoding="utf-8")
    monkeypatch.setattr(
        sys, "argv", ["check_test_ratchet.py", str(baseline), "--report", str(report)]
    )
    assert ratchet.main() == (0 if exit_status == 0 else 1)
    if exit_status == 1:
        assert "no FAILED or ERROR node IDs" in capsys.readouterr().err
    elif exit_status != 0:
        assert f"pytest exited {exit_status}" in capsys.readouterr().err
