from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

MODULE = Path(__file__).parents[1] / "deploy/korenet-prod/scripts/runtime_control_validator.py"
SPEC = importlib.util.spec_from_file_location("runtime_control_validator", MODULE)
assert SPEC and SPEC.loader
runtime = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runtime)


def snapshot() -> dict:
    return {
        "correlationId": "corr", "causationId": "capture", "capturedAtUtc": "2026-07-11T12:00:00Z",
        "pnr": {"state": "Armed", "killSwitchArmed": False},
        "services": [{"name": "api", "ready": True, "image": "registry/api@sha256:" + "a" * 64,
                      "environment": {}, "evidenceFresh": True}],
    }


def test_valid_snapshot_passes_deterministically() -> None:
    first = runtime.validate_runtime_snapshot(snapshot())
    second = runtime.validate_runtime_snapshot(snapshot())
    assert first["passed"] is True
    assert first["proofSha256"] == second["proofSha256"]


def test_snapshot_reports_all_critical_violations() -> None:
    value = snapshot()
    value["pnr"] = {"state": "Disarmed", "killSwitchArmed": True}
    value["services"][0].update({"ready": False, "image": "registry/api:latest", "evidenceFresh": False,
                                  "environment": {"PNR_PREFLIGHT_DISABLED": "true"}})
    result = runtime.validate_runtime_snapshot(value)
    assert result["passed"] is False
    assert len(result["findings"]) == 6


def test_cli_returns_two_for_control_failure(tmp_path: Path) -> None:
    value = snapshot()
    value["pnr"]["state"] = "Disarmed"
    source = tmp_path / "snapshot.json"
    source.write_text(json.dumps(value), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(MODULE), "--input", str(source)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert json.loads(result.stdout)["passed"] is False