from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WATCHDOG_DIR = ROOT / "infra" / "mcp-watchdog"
PWSH = shutil.which("pwsh") or shutil.which("powershell")
pytestmark = pytest.mark.skipif(PWSH is None, reason="PowerShell is required")


@pytest.fixture
def endpoint():
    routes: dict[str, list[tuple[int, str]]] = {}
    requests: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            requests.append(self.path)
            choices = routes.get(self.path, [(404, "{}")])
            status, body = choices.pop(0) if len(choices) > 1 else choices[0]
            data = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, _format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", routes, requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture
def watchdog(tmp_path: Path, endpoint):
    base, routes, requests = endpoint
    root = tmp_path / "isolated"
    script_dir = root / "infra" / "mcp-watchdog"
    script_dir.mkdir(parents=True)
    for name in (
        "mcp-watchdog.ps1",
        "mcp-health.ps1",
        "mcp-notifications.ps1",
        "health-check.ps1",
    ):
        shutil.copyfile(WATCHDOG_DIR / name, script_dir / name)
    script = script_dir / "mcp-watchdog.ps1"
    script.write_text(
        script.read_text(encoding="utf-8")
        .replace(r"Global\KoreNetMcpWatchdog", rf"Global\KoreNetMcpTest-{uuid.uuid4()}")
        .replace(
            r"Global\KoreNetMcpIntegrationHealth",
            rf"Global\KoreNetMcpTest-{uuid.uuid4()}",
        )
        .replace(
            r"Global\KoreNetMcpStartup", rf"Global\KoreNetMcpStartupTest-{uuid.uuid4()}"
        ),
        encoding="utf-8",
    )
    (root / "fixture.js").write_text("", encoding="utf-8")
    config = {
        "watchdog": {
            "pollIntervalSeconds": 1,
            "healthTimeoutSeconds": 2,
            "maxRestartAttempts": 2,
            "restartCooldownSeconds": 60,
            "publishToEventBus": False,
            "eventBusEndpoint": "https://watchdog.invalid/api/v1/events/error",
            "publishToTeams": False,
            "teamsEndpoint": "https://watchdog.invalid/api/v1/teams/send-message",
            "teamsChannel": "Infrastructure Errors",
        },
        "servers": [
            {
                "name": "fixture-mcp",
                "description": "isolated fixture",
                "port": int(base.rsplit(":", 1)[1]),
                "healthUrl": f"{base}/health",
                "mcpUrl": f"{base}/mcp",
                "severity": "HIGH",
                "errorCode": "MCP_FIXTURE_DOWN",
                "errorTopic": "korenet-infrastructure-errors",
                "restartStrategy": "local-process",
                "restartCommand": "node",
                "restartArgs": ["fixture.js"],
                "workingDirectory": ".",
            }
        ],
    }
    return root, script, config, routes, requests


def _write_config(root: Path, config: dict) -> Path:
    path = root / "watchdog.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


def _logs(script: Path) -> list[dict]:
    result: list[dict] = []
    for path in (script.parent / "logs").glob("mcp-watchdog-*.jsonl"):
        result.extend(
            json.loads(line.lstrip("\ufeff"))
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip("\ufeff ")
        )
    return result


def _run(
    script: Path, config_path: Path, *args: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            PWSH,
            "-NoProfile",
            "-File",
            str(script),
            "-ConfigPath",
            str(config_path),
            *args,
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def _run_until_polls(script: Path, config_path: Path, count: int) -> tuple[str, str]:
    process = subprocess.Popen(
        [
            PWSH,
            "-NoProfile",
            "-File",
            str(script),
            "-ConfigPath",
            str(config_path),
            "-DryRun",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    deadline = time.monotonic() + 25
    try:
        while time.monotonic() < deadline:
            health_failures = [
                entry
                for entry in _logs(script)
                if entry["error"]["code"] == "MCP_FIXTURE_DOWN"
            ]
            if len(health_failures) >= count:
                break
            if process.poll() is not None:
                break
            time.sleep(0.1)
    finally:
        if process.poll() is None:
            process.terminate()
        stdout, stderr = process.communicate(timeout=10)
    assert len(health_failures) >= count, stdout + stderr
    return stdout, stderr


def test_healthy_one_shot_exits_successfully(watchdog) -> None:
    root, script, config, routes, requests = watchdog
    routes["/health"] = [(200, '{"status":"healthy"}')]

    result = _run(script, _write_config(root, config), "-Once", "-DryRun")

    assert result.returncode == 0, result.stdout + result.stderr
    assert requests == ["/health"]
    assert not _logs(script)


def test_read_only_diagnostic_can_run_while_watchdog_is_active(watchdog) -> None:
    root, script, config, routes, requests = watchdog
    routes["/health"] = [(200, '{"status":"healthy"}')]
    config_path = _write_config(root, config)
    process = subprocess.Popen(
        [
            PWSH,
            "-NoProfile",
            "-File",
            str(script),
            "-ConfigPath",
            str(config_path),
            "-DryRun",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 15
        while not requests and process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.1)
        assert requests, "background watchdog did not start"
        result = _run(script, config_path, "-Once", "-DryRun")
    finally:
        if process.poll() is None:
            process.terminate()
        stdout, stderr = process.communicate(timeout=10)

    assert result.returncode == 0, result.stdout + result.stderr + stdout + stderr
    assert len(requests) >= 2


@pytest.mark.parametrize("mode", ["diagnostic", "once", "invalid_override"])
def test_watchdog_releases_instance_lock_before_its_host_exits(
    watchdog, mode: str
) -> None:
    root, script, config, routes, _ = watchdog
    routes["/health"] = [(200, '{"status":"healthy"}')]
    config_path = _write_config(root, config)
    ready = root / "diagnostic-ready"
    release = root / "diagnostic-release"
    first_args = {
        "diagnostic": "-Once -DryRun",
        "once": "-Once",
        "invalid_override": "-DryRun -PollIntervalSeconds 0",
    }[mode]
    second_args = ("-Once", "-DryRun") if mode == "diagnostic" else ("-Once",)
    expected_error = "$true" if mode == "invalid_override" else "$false"
    command = f"""
$failedAsExpected = $false
try {{
    & {_ps_string(str(script))} -ConfigPath {_ps_string(str(config_path))} {first_args}
}} catch {{
    if (-not {expected_error} -or $_.Exception.Message -notmatch 'must be positive') {{ throw }}
    $failedAsExpected = $true
}}
if ({expected_error} -and -not $failedAsExpected) {{ throw 'Expected poll override rejection' }}
Set-Content -LiteralPath {_ps_string(str(ready))} -Value 'ready'
while (-not (Test-Path -LiteralPath {_ps_string(str(release))})) {{ Start-Sleep -Milliseconds 100 }}
"""
    host = subprocess.Popen(
        [PWSH, "-NoProfile", "-Command", command],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 15
        while (
            not ready.exists() and host.poll() is None and time.monotonic() < deadline
        ):
            time.sleep(0.1)
        assert ready.exists(), "first diagnostic did not complete"
        result = _run(script, config_path, *second_args)
        assert result.returncode == 0, result.stdout + result.stderr
        release.write_text("release", encoding="utf-8")
        stdout, stderr = host.communicate(timeout=10)
        assert host.returncode == 0, stdout + stderr
    finally:
        if host.poll() is None:
            host.terminate()
            host.communicate(timeout=10)


def test_failed_health_is_not_masked_by_healthy_mcp(watchdog) -> None:
    root, script, config, routes, requests = watchdog
    routes["/health"] = [(400, "{}")]
    routes["/mcp"] = [(200, "{}")]

    result = _run(script, _write_config(root, config), "-Once", "-DryRun")

    assert result.returncode == 1, result.stdout + result.stderr
    assert requests == ["/health", "/health"]
    assert "[DryRun] Would execute" in result.stdout
    entry = _logs(script)[0]
    assert entry["context"]["healthReason"] == "HTTP_400"
    assert entry["context"]["httpStatus"] == 400
    assert entry["eventType"] == "watchdog.error"
    assert entry["correlationId"] == entry["causationId"]


def test_pre_restart_health_recheck_avoids_race(watchdog) -> None:
    root, script, config, routes, requests = watchdog
    routes["/health"] = [(503, "{}"), (200, '{"healthy":true}')]

    result = _run(script, _write_config(root, config), "-Once", "-DryRun")

    assert result.returncode == 0, result.stdout + result.stderr
    assert requests == ["/health", "/health"]
    assert "recovered before restart" in result.stdout
    assert "Would execute" not in result.stdout


def test_restart_is_deferred_while_startup_holds_the_shared_lock(watchdog) -> None:
    root, script, config, routes, requests = watchdog
    routes["/health"] = [(503, "{}")]
    config["watchdog"]["restartLockTimeoutSeconds"] = 1
    match = re.search(
        r'New-Object System\.Threading\.Mutex\(\$false, "(Global\\KoreNetMcpStartupTest-[^"]+)"\)',
        script.read_text(encoding="utf-8"),
    )
    assert match
    ready = root / "lock-ready"
    release = root / "lock-release"
    command = f"""
$mutex = [System.Threading.Mutex]::new($false, {_ps_string(match.group(1))})
[void]$mutex.WaitOne()
try {{
    Set-Content -LiteralPath {_ps_string(str(ready))} -Value 'ready'
    while (-not (Test-Path -LiteralPath {_ps_string(str(release))})) {{ Start-Sleep -Milliseconds 100 }}
}} finally {{ $mutex.ReleaseMutex(); $mutex.Dispose() }}
"""
    holder = subprocess.Popen(
        [PWSH, "-NoProfile", "-Command", command],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 15
        while (
            not ready.exists() and holder.poll() is None and time.monotonic() < deadline
        ):
            time.sleep(0.1)
        assert ready.exists(), "lock holder did not start"
        result = _run(script, _write_config(root, config), "-Once", "-DryRun")
        assert result.returncode == 1, result.stdout + result.stderr
        assert "restart deferred while MCP startup is in progress" in result.stdout
        assert "Would execute" not in result.stdout
        assert requests == ["/health"]
        stdout, stderr = _run_until_polls(script, root / "watchdog.json", 4)
        assert not stderr, stderr
        assert "Would execute" not in stdout
        assert (
            sum(
                entry["error"]["code"] == "MCP_STARTUP_LOCK_TIMEOUT"
                for entry in _logs(script)
            )
            == 1
        )
        release.write_text("release", encoding="utf-8")
        stdout, stderr = holder.communicate(timeout=10)
        assert holder.returncode == 0, stdout + stderr
        resumed = _run(script, root / "watchdog.json", "-Once", "-DryRun")
        assert "Would execute" in resumed.stdout
    finally:
        if holder.poll() is None:
            holder.terminate()
            holder.communicate(timeout=10)


def test_restart_cooldown_does_not_consume_attempts_per_poll(watchdog) -> None:
    root, script, config, routes, _ = watchdog
    routes["/health"] = [(503, "{}")]

    stdout, stderr = _run_until_polls(script, _write_config(root, config), 3)

    assert not stderr, stderr
    assert stdout.count("Would execute") == 1
    assert "restart is in cooldown" in stdout
    assert not any(
        entry["error"]["code"].endswith("_ESCALATED") for entry in _logs(script)
    )


def test_exhausted_restart_budget_escalates_once(watchdog) -> None:
    root, script, config, routes, _ = watchdog
    routes["/health"] = [(503, "{}")]
    config["watchdog"]["maxRestartAttempts"] = 1

    stdout, stderr = _run_until_polls(script, _write_config(root, config), 3)

    assert not stderr, stderr
    assert stdout.count("Would execute") == 1
    assert (
        sum(entry["error"]["code"].endswith("_ESCALATED") for entry in _logs(script))
        == 1
    )


def test_missing_restart_script_is_reported_without_spawning(watchdog) -> None:
    root, script, config, routes, _ = watchdog
    routes["/health"] = [(503, "{}")]
    (root / "fixture.js").unlink()

    result = _run(script, _write_config(root, config), "-Once")

    assert result.returncode == 1, result.stdout + result.stderr
    assert "restart script" in result.stdout.lower()
    assert any(
        entry["error"]["code"] == "MCP_FIXTURE_DOWN_RESTART_FAILED"
        for entry in _logs(script)
    )


@pytest.mark.parametrize(
    "restart",
    [
        {
            "restartStrategy": "cluster-managed",
            "restartCommand": "kubectl",
            "restartArgs": ["rollout"],
        },
        {
            "restartStrategy": "docker",
            "restartCommand": "docker",
            "restartArgs": ["restart", "other"],
        },
        {
            "restartStrategy": "local-process",
            "restartCommand": "node",
            "restartArgs": ["--eval"],
        },
        {
            "restartStrategy": "docker",
            "restartCommand": "docker",
            "restartArgs": ["restart", "fixture-mcp"],
            "fallbackRestartCommand": "powershell",
            "fallbackRestartArgs": ["fixture.js"],
        },
    ],
)
def test_unsupported_restart_commands_fail_without_execution(
    watchdog, restart: dict
) -> None:
    root, script, config, routes, _ = watchdog
    routes["/health"] = [(503, "{}")]
    config["servers"][0].update(restart)

    result = _run(script, _write_config(root, config), "-Once", "-DryRun")

    assert result.returncode == 1, result.stdout + result.stderr
    assert "Would execute" not in result.stdout
    assert any(
        entry["error"]["code"] == "MCP_FIXTURE_DOWN_RESTART_FAILED"
        for entry in _logs(script)
    )


def test_invalid_poll_override_fails(watchdog) -> None:
    root, script, config, routes, _ = watchdog
    routes["/health"] = [(200, '{"status":"healthy"}')]

    result = _run(
        script, _write_config(root, config), "-Once", "-PollIntervalSeconds", "0"
    )

    assert result.returncode != 0
    assert "must be positive" in result.stderr


def _ps_string(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _run_with_mock_delivery(
    watchdog, publisher: str, teams_delivered: bool
) -> tuple[subprocess.CompletedProcess[str], list[dict]]:
    root, script, config, routes, _ = watchdog
    routes["/health"] = [(503, "{}")]
    config["watchdog"]["maxRestartAttempts"] = 0
    config["watchdog"]["publishToEventBus"] = True
    config["watchdog"]["publishToTeams"] = True
    config_path = _write_config(root, config)
    capture = root / "requests.jsonl"
    delivered = "$true" if teams_delivered else "$false"
    status = "SENT" if teams_delivered else "DELIVERY_FAILED"
    command = f"""
$env:KORENET_MCP_JWT = 'test-credential-not-valid'
$env:KORENET_MCP_CLIENT_CERT_THUMBPRINT = '{'a' * 40}'
function Invoke-RestMethod {{
    [CmdletBinding()]
    param([string]$Uri, [string]$Method, [string]$Body, [string]$ContentType,
          [hashtable]$Headers, [int]$TimeoutSec, [string]$CertificateThumbprint)
    [pscustomobject]@{{
        uri = $Uri
        body = ($Body | ConvertFrom-Json)
        certificateConfigured = $PSBoundParameters.ContainsKey('CertificateThumbprint')
        bearerConfigured = $Headers.Authorization -ceq 'Bearer test-credential-not-valid'
    }} | ConvertTo-Json -Compress -Depth 10 | Add-Content -LiteralPath {_ps_string(str(capture))} -Encoding UTF8
    if ($Uri -like '*/events/error') {{
        return [pscustomobject]@{{ publisher = {_ps_string(publisher)}; topic = 'korenet-infrastructure-errors'; messageId = 'test-message' }}
    }}
    return [pscustomobject]@{{ status = '{status}'; message = [pscustomobject]@{{ delivered = {delivered} }} }}
}}
& {_ps_string(str(script))} -ConfigPath {_ps_string(str(config_path))} -Once
exit $LASTEXITCODE
"""
    result = subprocess.run(
        [PWSH, "-NoProfile", "-Command", command],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    captured = []
    if capture.exists():
        captured = [
            json.loads(line.lstrip("\ufeff"))
            for line in capture.read_text(encoding="utf-8").splitlines()
            if line.strip("\ufeff ")
        ]
    return result, captured


def test_error_and_teams_delivery_use_confirmed_contracts(watchdog) -> None:
    _, script, _, _, _ = watchdog

    result, captured = _run_with_mock_delivery(
        watchdog, "azure-service-bus-eventbus", True
    )

    assert result.returncode == 1, result.stdout + result.stderr
    assert len(captured) == 4, result.stdout + result.stderr
    assert all(request["certificateConfigured"] for request in captured)
    assert all(request["bearerConfigured"] for request in captured)
    event = next(
        request["body"] for request in captured if "/events/error" in request["uri"]
    )
    assert event["errorCode"] == "MCP_FIXTURE_DOWN"
    assert event["component"] == "mcp-watchdog"
    assert event["message"]
    assert event["details"]["healthReason"] == "HTTP_503"
    assert event["eventType"] == "watchdog.error"
    assert event["correlationId"] == event["causationId"]
    teams = next(request["body"] for request in captured if "/teams/" in request["uri"])
    assert teams["channel_name"] == "Infrastructure Errors"
    assert "eventBus=SERVICE_BUS" in teams["message"]
    assert not any(
        entry["error"]["code"].endswith("DELIVERY_FAILED") for entry in _logs(script)
    )


def test_event_hub_fallback_does_not_claim_service_bus_delivery(watchdog) -> None:
    _, script, _, _, _ = watchdog

    result, captured = _run_with_mock_delivery(watchdog, "azure-eventhub", True)

    assert result.returncode == 1, result.stdout + result.stderr
    assert any(
        entry["error"]["code"] == "MCP_WATCHDOG_EVENT_PUBLISH_FAILED"
        and entry["context"]["reason"] == "UNCONFIRMED_RECEIPT"
        for entry in _logs(script)
    )
    teams = next(request["body"] for request in captured if "/teams/" in request["uri"])
    assert "eventBus=UNCONFIRMED" in teams["message"]


def test_teams_failure_is_logged_and_routed_to_eventbus(watchdog) -> None:
    _, script, _, _, _ = watchdog

    result, captured = _run_with_mock_delivery(
        watchdog, "azure-service-bus-eventbus", False
    )

    assert result.returncode == 1, result.stdout + result.stderr
    assert any(
        entry["error"]["code"] == "MCP_WATCHDOG_TEAMS_DELIVERY_FAILED"
        for entry in _logs(script)
    )
    assert any(
        request["body"].get("errorCode") == "MCP_WATCHDOG_TEAMS_DELIVERY_FAILED"
        for request in captured
        if "/events/error" in request["uri"]
    )


def test_legacy_integration_health_check_never_restarts_listeners(watchdog) -> None:
    root, script, config, routes, requests = watchdog
    routes["/health"] = [(503, "{}")]
    integration_path = root / "integration.json"
    integration_path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "fixture": {
                        "healthEndpoint": config["servers"][0]["healthUrl"],
                        "url": config["servers"][0]["mcpUrl"],
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            PWSH,
            "-NoProfile",
            "-File",
            str(script.parent / "health-check.ps1"),
            "-ConfigPath",
            str(integration_path),
            "-WatchdogConfigPath",
            str(_write_config(root, config)),
            "-DryRun",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )

    assert result.returncode == 1, result.stdout + result.stderr
    assert requests == ["/health"]
    assert "observation-only" in result.stdout
    assert "Would execute" not in result.stdout
    assert any(
        entry["error"]["code"] == "MCP_INTEGRATION_HEALTH_FAILED"
        for entry in _logs(script)
    )
