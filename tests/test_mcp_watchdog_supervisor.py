from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WATCHDOG_DIR = ROOT / "infra" / "mcp-watchdog"
PWSH = shutil.which("pwsh") or shutil.which("powershell")
pytestmark = pytest.mark.skipif(PWSH is None, reason="PowerShell is required")


def _ps_string(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _read_json_lines(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [
        json.loads(line.lstrip("\ufeff"))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip("\ufeff ")
    ]


@pytest.fixture
def supervisor(tmp_path: Path) -> Path:
    script_dir = tmp_path / "infra" / "mcp-watchdog"
    script_dir.mkdir(parents=True)
    for name in ("mcp-watchdog-supervisor.ps1", "mcp-notifications.ps1"):
        shutil.copyfile(WATCHDOG_DIR / name, script_dir / name)
    (script_dir / "start-mcp-servers.ps1").write_text("exit 5\n", encoding="utf-8")
    (script_dir / "mcp-watchdog.ps1").write_text(
        "throw 'isolated watchdog failure'\n", encoding="utf-8"
    )
    return script_dir


def _run_supervisor(script_dir: Path, capture: Path) -> subprocess.Popen[str]:
    command = f"""
$env:KORENET_MCP_JWT = 'test-credential-not-valid'
function Start-Sleep {{
    [CmdletBinding()] param([int]$Seconds)
    [Threading.Thread]::Sleep(100)
}}
function Invoke-RestMethod {{
    [CmdletBinding()]
    param([string]$Uri, [string]$Method, [string]$Body, [string]$ContentType,
          [hashtable]$Headers, [int]$TimeoutSec)
    [pscustomobject]@{{
        uri = $Uri
        body = ($Body | ConvertFrom-Json)
        bearerConfigured = $Headers.Authorization -ceq 'Bearer test-credential-not-valid'
    }} | ConvertTo-Json -Compress -Depth 10 | Add-Content -LiteralPath {_ps_string(str(capture))} -Encoding UTF8
    if ($Uri -like '*/events/error') {{
        return [pscustomobject]@{{ publisher = 'azure-service-bus-eventbus'; topic = 'korenet-infrastructure-errors'; messageId = 'test-message' }}
    }}
    return [pscustomobject]@{{ status = 'SENT'; message = [pscustomobject]@{{ delivered = $true }} }}
}}
& {_ps_string(str(script_dir / 'mcp-watchdog-supervisor.ps1'))}
"""
    return subprocess.Popen(
        [PWSH, "-NoProfile", "-Command", command],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _wait_for(predicate, process: subprocess.Popen[str]) -> None:
    deadline = time.monotonic() + 15
    last_error = None
    while time.monotonic() < deadline and process.poll() is None:
        try:
            if predicate():
                return
        except json.JSONDecodeError as exc:
            last_error = exc
        time.sleep(0.1)
    raise AssertionError(
        "supervisor did not produce the expected result"
    ) from last_error


def test_supervisor_reports_startup_and_watchdog_failures_without_alert_flood(
    supervisor: Path,
) -> None:
    (supervisor / "mcp-servers.json").write_text(
        json.dumps(
            {
                "watchdog": {
                    "publishToEventBus": True,
                    "eventBusEndpoint": "https://watchdog.invalid/api/v1/events/error",
                    "publishToTeams": True,
                    "teamsEndpoint": "https://watchdog.invalid/api/v1/teams/send-message",
                    "teamsChannel": "Infrastructure Errors",
                }
            }
        ),
        encoding="utf-8",
    )
    capture = supervisor / "requests.jsonl"
    process = _run_supervisor(supervisor, capture)
    try:
        _wait_for(lambda: len(_read_json_lines(capture)) >= 4, process)
        time.sleep(0.5)
        requests = _read_json_lines(capture)
    finally:
        if process.poll() is None:
            process.terminate()
        stdout, stderr = process.communicate(timeout=10)

    assert len(requests) == 4, stdout + stderr
    assert all(request["bearerConfigured"] for request in requests)
    events = [
        request["body"] for request in requests if "/events/error" in request["uri"]
    ]
    assert {event["errorCode"] for event in events} == {
        "MCP_STARTUP_FAILED",
        "MCP_WATCHDOG_CRASHED",
    }
    assert all(event["source"] == "mcp-watchdog-supervisor" for event in events)
    assert all(event["correlationId"] == event["causationId"] for event in events)
    alerts = [request["body"] for request in requests if "/teams/" in request["uri"]]
    assert len(alerts) == 2
    assert all("eventBus=SERVICE_BUS" in alert["message"] for alert in alerts)
    assert (
        len(_read_json_lines(supervisor / "logs" / "mcp-watchdog-supervisor.log")) > 2
    )


def test_supervisor_logs_when_notification_config_is_unavailable(
    supervisor: Path,
) -> None:
    capture = supervisor / "requests.jsonl"
    log = supervisor / "logs" / "mcp-watchdog-supervisor.log"
    process = _run_supervisor(supervisor, capture)
    try:
        _wait_for(
            lambda: any(
                "configuration is unavailable" in row["message"]
                for row in _read_json_lines(log)
            ),
            process,
        )
    finally:
        if process.poll() is None:
            process.terminate()
        process.communicate(timeout=10)

    assert not capture.exists()
    assert any(
        "only be logged locally" in row["message"] for row in _read_json_lines(log)
    )
