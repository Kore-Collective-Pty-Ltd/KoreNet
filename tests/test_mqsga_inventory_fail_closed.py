"""Regression tests for the fail-closed MQSGA inventory runner."""

import importlib.util
import json
from pathlib import Path
from unittest.mock import Mock

import pytest


@pytest.fixture
def runner():
    path = (
        Path(__file__).resolve().parents[1]
        / "Scripts"
        / "mqsga"
        / "mqsga_certification_run.py"
    )
    spec = importlib.util.spec_from_file_location("mqsga_inventory", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_non_diagnostic_run_never_connects(runner, monkeypatch):
    monkeypatch.setenv("MQSGA_DRY_RUN", "false")
    connect = Mock(side_effect=AssertionError("must not connect"))
    monkeypatch.setattr(runner, "connect_sql", connect)
    assert runner.main() == 2
    connect.assert_not_called()


def test_inventory_only_reports_not_evidenced(runner, monkeypatch, tmp_path):
    monkeypatch.setenv("MQSGA_DRY_RUN", "true")
    monkeypatch.delenv("MQSGA_CAPABILITIES", raising=False)
    monkeypatch.setattr(runner, "RESULTS_PATH", str(tmp_path / "results.json"))
    monkeypatch.setattr(runner, "LOG_PATH", str(tmp_path / "log.txt"))
    conn = Mock()
    cur = conn.cursor.return_value
    cur.fetchall.return_value = [("OMEGA-04",), ("OMEGA-A17",)]
    monkeypatch.setattr(runner, "connect_sql", lambda: conn)
    assert runner.main() == 0
    cur.execute.assert_called_once()
    assert cur.execute.call_args.args[0].startswith("SELECT ")
    conn.commit.assert_not_called()
    conn.close.assert_called_once()
    report = json.loads((tmp_path / "results.json").read_text())
    assert report["certification"] == "NOT_EVIDENCED"
    assert len(report["results"]) == 2
    assert {r["verdict"] for r in report["results"]} == {"NOT_EVIDENCED"}


def test_unknown_capability_fails_closed(runner, monkeypatch):
    monkeypatch.setenv("MQSGA_CAPABILITIES", "UNKNOWN")
    cur = Mock()
    cur.fetchall.return_value = [("OMEGA-04",)]
    with pytest.raises(RuntimeError, match="not registered"):
        runner.discover_capabilities(cur)
