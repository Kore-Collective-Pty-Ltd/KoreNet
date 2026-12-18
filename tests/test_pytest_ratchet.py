import os
import runpy
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
RATCHET = runpy.run_path(str(ROOT / "Scripts/check_test_ratchet.py"))


@pytest.mark.parametrize("kind", ["FAILED", "ERROR"])
@pytest.mark.parametrize("parameter", ["United States", "with - separator"])
def test_result_parser_preserves_parameter_spaces(kind, parameter):
    node = f"tests/test_probe.py::test_country[{parameter}]"
    assert RATCHET["parse_results"]([f"{kind} {node} - RuntimeError: probe"]) == {node}


def test_result_parser_ignores_ordinary_log_lines():
    assert not RATCHET["parse_results"](
        ["ERROR    root:test_probe.py:12 fixture unavailable"]
    )


def _run_ratchet(tmp_path, monkeypatch, report, known=""):
    baseline = tmp_path / "known-failures.txt"
    baseline.write_text(known, encoding="utf-8")
    report_path = tmp_path / "pytest-report.txt"
    report_path.write_text(report, encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        ["check_test_ratchet.py", str(baseline), "--report", str(report_path)],
    )
    return RATCHET["main"]()


@pytest.mark.parametrize("status", [None, 1, 2, 124, 137])
def test_unaccounted_or_incomplete_failure_cannot_pass(tmp_path, monkeypatch, status):
    report = "" if status is None else f"PYTEST_EXIT={status}\n"
    assert _run_ratchet(tmp_path, monkeypatch, report) == 1


def test_successful_empty_failure_report_passes(tmp_path, monkeypatch):
    assert _run_ratchet(tmp_path, monkeypatch, "PYTEST_EXIT=0\n") == 0


def test_existing_failure_remains_quarantined(tmp_path, monkeypatch):
    node = "tests/test_probe.py::test_known"
    assert (
        _run_ratchet(
            tmp_path, monkeypatch, f"FAILED {node} - assertion\nPYTEST_EXIT=1\n", node
        )
        == 0
    )


def test_setup_error_cannot_hide_behind_known_failure(tmp_path, monkeypatch):
    known = "tests/test_probe.py::test_known"
    report = (
        f"FAILED {known} - assertion\n"
        "ERROR tests/test_probe.py::test_setup_error - RuntimeError: fixture\n"
        "PYTEST_EXIT=1\n"
    )
    assert _run_ratchet(tmp_path, monkeypatch, report, known) == 1


def test_ci_reports_real_fixture_errors(tmp_path, monkeypatch):
    workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    step = next(
        step
        for step in workflow["jobs"]["test"]["steps"]
        if step["name"] == "Run tests"
    )
    command = next(
        shlex.split(line)
        for line in step["run"].splitlines()
        if line.strip().startswith("timeout ")
    )
    reporting = next(token for token in command if token.startswith("-r"))
    assert {"f", "E"} <= set(reporting[2:])
    probe = tmp_path / "test_probe.py"
    probe.write_text(
        "import pytest\n"
        "@pytest.fixture\n"
        "def unavailable():\n"
        "    raise RuntimeError('fixture unavailable')\n"
        "def test_setup_error(unavailable):\n"
        "    pass\n",
        encoding="utf-8",
    )
    config = tmp_path / "pytest.ini"
    config.write_text("[pytest]\n", encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "test_probe.py",
            "--noconftest",
            "-c",
            str(config),
            "-q",
            reporting,
            "-p",
            "no:cacheprovider",
        ],
        cwd=tmp_path,
        env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "test_probe.py::test_setup_error" in RATCHET["parse_results"](
        result.stdout.splitlines()
    )
    assert (
        _run_ratchet(
            tmp_path,
            monkeypatch,
            result.stdout + f"\nPYTEST_EXIT={result.returncode}\n",
        )
        == 1
    )
