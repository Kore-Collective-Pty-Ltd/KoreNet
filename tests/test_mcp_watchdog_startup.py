from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WATCHDOG_DIR = ROOT / "infra" / "mcp-watchdog"
PWSH = shutil.which("pwsh") or shutil.which("powershell")
pytestmark = pytest.mark.skipif(PWSH is None, reason="PowerShell is required")


def _ps_string(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


@pytest.fixture
def startup(tmp_path: Path):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            data = b'{"status":"healthy"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, _format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    root = tmp_path / "workspace"
    script_dir = root / "infra" / "mcp-watchdog"
    server_dir = script_dir / "servers"
    server_dir.mkdir(parents=True)
    for name in ("start-mcp-servers.ps1", "mcp-health.ps1", "mcp-process.ps1"):
        shutil.copyfile(WATCHDOG_DIR / name, script_dir / name)
    script = script_dir / "start-mcp-servers.ps1"
    script.write_text(
        script.read_text(encoding="utf-8").replace(
            r"Global\KoreNetMcpStartup", rf"Global\KoreNetMcpStartupTest-{uuid.uuid4()}"
        ),
        encoding="utf-8",
    )
    (server_dir / "fixture-mcp.js").write_text("", encoding="utf-8")
    (script_dir / "mcp-servers.json").write_text(
        json.dumps({"servers": [{"name": "fixture-mcp", "port": server.server_port}]}),
        encoding="utf-8",
    )
    try:
        yield root, script, server_dir / "fixture-mcp.js"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _run(startup, *, kill: bool) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    root, script, _ = startup
    actions = root / "actions.txt"
    kill_arg = "-KillExisting" if kill else ""
    command = f"""
$global:mockStopped = $false
function Get-NetTCPConnection {{
    [CmdletBinding()]
    param([int]$LocalPort, [string]$State)
    if (-not $global:mockStopped) {{ [pscustomobject]@{{ OwningProcess = 4242 }} }}
}}
function Get-Process {{
    [CmdletBinding()]
    param([int]$Id)
    [pscustomobject]@{{ Id = $Id; Path = 'C:\\Program Files\\nodejs\\node.exe'; StartTime = [datetime]'2026-01-01T00:00:00Z' }}
}}
function Stop-Process {{
    [CmdletBinding()]
    param([int]$Id, [switch]$Force)
    Add-Content -LiteralPath {_ps_string(str(actions))} -Value "stop:$Id"
    $global:mockStopped = $true
}}
function Start-Process {{
    [CmdletBinding()]
    param([string]$FilePath, [string[]]$ArgumentList, [string]$WorkingDirectory,
          [string]$RedirectStandardOutput, [string]$RedirectStandardError,
          [switch]$NoNewWindow, [switch]$PassThru)
    Add-Content -LiteralPath {_ps_string(str(actions))} -Value 'start'
    [pscustomobject]@{{ Id = 5000; StartTime = [datetime]'2026-01-02T00:00:00Z' }}
}}
function Start-Sleep {{ [CmdletBinding()] param([int]$Seconds, [int]$Milliseconds) }}
function az {{ Add-Content -LiteralPath {_ps_string(str(actions))} -Value 'az'; throw 'Unexpected Azure CLI call' }}
function kubectl {{ Add-Content -LiteralPath {_ps_string(str(actions))} -Value 'kubectl'; throw 'Unexpected cluster call' }}
& {_ps_string(str(script))} {kill_arg}
$code = $LASTEXITCODE
Add-Content -LiteralPath {_ps_string(str(actions))} -Value 'caller-resumed'
exit $code
"""
    environment = os.environ.copy()
    for name in (
        "KORENET_MCP_JWT",
        "KORENET_API_TOKEN",
        "KORENET_BEARER_TOKEN",
        "KORENET_JWT_SECRET",
        "GRAPH_TENANT_ID",
        "GRAPH_CLIENT_ID",
        "GRAPH_CLIENT_SECRET",
        "TEAMS_TEAM_ID",
        "TEAMS_CHANNEL_ID",
        "TEAMS_WEBHOOK_URL",
        "KORENET_AGENT_AUTH_KEY",
    ):
        environment[name] = "test.value.only"
    result = subprocess.run(
        [PWSH, "-NoProfile", "-Command", command],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
        env=environment,
    )
    action_list = (
        actions.read_text(encoding="utf-8-sig").splitlines() if actions.exists() else []
    )
    return result, action_list


def test_occupied_unowned_port_is_never_stopped(startup) -> None:
    root, _, _ = startup

    result, actions = _run(startup, kill=True)

    assert result.returncode == 1, result.stdout + result.stderr
    assert "Refusing to stop unverified listener" in result.stdout
    assert actions == ["caller-resumed"]
    ownership = root / "infra" / "mcp-watchdog" / "logs" / "mcp-servers-owned.json"
    assert json.loads(ownership.read_text(encoding="utf-8-sig")) == {}


def test_explicit_restart_only_stops_verified_owned_listener(startup) -> None:
    root, _, server_script = startup
    log_dir = root / "infra" / "mcp-watchdog" / "logs"
    log_dir.mkdir()
    (log_dir / "mcp-servers-owned.json").write_text(
        json.dumps(
            {
                "fixture-mcp": {
                    "pid": 4242,
                    "startedUtc": "2026-01-01T00:00:00.0000000Z",
                    "scriptPath": str(server_script),
                }
            }
        ),
        encoding="utf-8",
    )

    result, actions = _run(startup, kill=True)

    assert result.returncode == 0, result.stdout + result.stderr
    assert actions == ["stop:4242", "start", "caller-resumed"]
    ownership = json.loads(
        (log_dir / "mcp-servers-owned.json").read_text(encoding="utf-8-sig")
    )
    assert ownership["fixture-mcp"]["pid"] == 5000


def test_normal_start_preserves_existing_listener_without_external_side_effects(
    startup,
) -> None:
    result, actions = _run(startup, kill=False)

    assert result.returncode == 0, result.stdout + result.stderr
    assert actions == ["caller-resumed"]


def test_stale_process_start_time_prevents_pid_reuse_restart(startup) -> None:
    root, _, server_script = startup
    log_dir = root / "infra" / "mcp-watchdog" / "logs"
    log_dir.mkdir()
    (log_dir / "mcp-servers-owned.json").write_text(
        json.dumps(
            {
                "fixture-mcp": {
                    "pid": 4242,
                    "startedUtc": "2025-01-01T00:00:00.0000000Z",
                    "scriptPath": str(server_script),
                }
            }
        ),
        encoding="utf-8",
    )

    result, actions = _run(startup, kill=True)

    assert result.returncode == 1, result.stdout + result.stderr
    assert "PROCESS_IDENTITY_MISMATCH" in result.stdout
    assert actions == ["caller-resumed"]
