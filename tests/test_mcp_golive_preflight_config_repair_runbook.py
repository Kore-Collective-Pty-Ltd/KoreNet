from __future__ import annotations

import importlib.util
import json
import os
import subprocess
from pathlib import Path
from unittest.mock import patch

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "Scripts"
    / "rb_mcp_golive_preflight_config_repair_001.py"
)
SPEC = importlib.util.spec_from_file_location("golive_config_repair", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def completed(
    args: list[str], stdout: str = "", returncode: int = 0
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args, returncode, stdout=stdout, stderr="")


def governance_env(execute: bool) -> dict[str, str]:
    return {
        "KORENET_RUNBOOK_ID": MODULE.RUNBOOK_ID,
        "KORENET_CONFIRMATION_PHRASE": MODULE.EXPECTED_CONFIRMATION,
        "KORENET_CORRELATION_ID": "42bf9b8a-ad88-4305-aeeb-cabc835f6ae0",
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(
            {
                "execute": execute,
                "executionFlag": execute,
                "executionIntentObject": {
                    "runbookId": MODULE.RUNBOOK_ID,
                    "action": "repair-mcp-golive-pnr-preflight-config",
                },
            }
        ),
    }


def test_dry_run_uses_server_validation_without_restart() -> None:
    current = {
        "data": {
            "PNR_PREFLIGHT_URL": "https://pnr.korenet.cloud",
            "PNR_PREFLIGHT_DISABLED": "true",
        }
    }
    calls: list[list[str]] = []

    def fake_kubectl(
        args: list[str], timeout: int = 240
    ) -> subprocess.CompletedProcess[str]:
        del timeout
        calls.append(args)
        if "get" in args:
            return completed(args, json.dumps(current))
        return completed(args, json.dumps({"data": MODULE.desired_values()}))

    with (
        patch.dict(os.environ, governance_env(False), clear=True),
        patch.object(MODULE, "run_kubectl", fake_kubectl),
    ):
        result = MODULE.execute_repair(MODULE.load_parameters())

    assert result["status"] == "DRY_RUN"
    assert any("--dry-run=server" in call for call in calls)
    assert not any("rollout" in call for call in calls)


def test_live_readiness_failure_restores_previous_config_and_rolls_back() -> None:
    previous = {
        "PNR_PREFLIGHT_URL": "https://pnr.korenet.cloud",
        "PNR_PREFLIGHT_DISABLED": "true",
    }
    patches: list[dict[str, object]] = []
    restart_count = 0

    def fake_read_config() -> dict[str, str]:
        return previous if not patches else MODULE.desired_values()

    def fake_patch(values: dict[str, str | None], *, dry_run: bool) -> None:
        assert not dry_run
        patches.append(values)

    def fake_restart() -> None:
        nonlocal restart_count
        restart_count += 1

    with (
        patch.dict(os.environ, governance_env(True), clear=True),
        patch.object(MODULE, "read_config", fake_read_config),
        patch.object(MODULE, "patch_config", fake_patch),
        patch.object(MODULE, "restart_and_wait", fake_restart),
        patch.object(MODULE, "probe_readiness", side_effect=RuntimeError("not ready")),
    ):
        try:
            MODULE.execute_repair(MODULE.load_parameters())
        except SystemExit as error:
            assert error.code == 1
        else:
            raise AssertionError("repair failure did not fail closed")

    assert patches == [MODULE.desired_values(), previous]
    assert restart_count == 2


def test_live_success_verifies_readiness() -> None:
    current = {
        "PNR_PREFLIGHT_URL": "https://pnr.korenet.cloud",
        "PNR_PREFLIGHT_DISABLED": "true",
    }
    readiness_calls = 0

    def fake_read_config() -> dict[str, str]:
        return current if readiness_calls == 0 else MODULE.desired_values()

    def ready() -> None:
        nonlocal readiness_calls
        readiness_calls += 1

    with (
        patch.dict(os.environ, governance_env(True), clear=True),
        patch.object(
            MODULE, "read_config", side_effect=[current, MODULE.desired_values()]
        ),
        patch.object(MODULE, "patch_config"),
        patch.object(MODULE, "restart_and_wait"),
        patch.object(MODULE, "probe_readiness", side_effect=ready),
    ):
        result = MODULE.execute_repair(MODULE.load_parameters())

    assert result["status"] == "COMPLETED_LOCAL"
    assert readiness_calls == 1
