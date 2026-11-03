from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "infra" / "mcp-watchdog" / "validate-mcp-lifecycle.ps1"
PWSH = shutil.which("pwsh") or shutil.which("powershell")
pytestmark = pytest.mark.skipif(PWSH is None, reason="PowerShell is required")


def _fixture(root: Path, servers: list[dict], watchdog: list[dict]) -> None:
    (root / ".vscode").mkdir()
    (root / "infra" / "mcp-watchdog").mkdir(parents=True)
    (root / ".vscode" / "mcp.json").write_text(
        json.dumps({"servers": {entry.pop("name"): entry for entry in servers}}),
        encoding="utf-8",
    )
    (root / ".vscode" / "settings.json").write_text(
        json.dumps({"chat.mcp.autostart": "newAndOutdated"}), encoding="utf-8"
    )
    (root / "infra" / "mcp-watchdog" / "mcp-servers.json").write_text(
        json.dumps({"servers": watchdog}), encoding="utf-8"
    )
    for name in (
        "mcp-watchdog.ps1",
        "mcp-health.ps1",
        "mcp-notifications.ps1",
        "mcp-process.ps1",
        "start-mcp-servers.ps1",
        "mcp-watchdog-supervisor.ps1",
        "health-check.ps1",
    ):
        (root / "infra" / "mcp-watchdog" / name).write_text("", encoding="utf-8")


def _run(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [PWSH, "-NoProfile", "-File", str(SCRIPT), "-RepoRoot", str(root)],
        capture_output=True,
        text=True,
        check=False,
        timeout=45,
    )


def _proxy() -> dict:
    return {
        "name": "local-proxy",
        "healthUrl": "http://127.0.0.1:8787/healthz",
        "mcpUrl": "",
        "restartStrategy": "local-process",
        "restartCommand": "node",
        "restartArgs": [str(Path("Tools", "mcp-mtls-proxy", "proxy.js"))],
    }


def _docker() -> dict:
    return {
        "name": "local-mcp",
        "healthUrl": "http://127.0.0.1:9091/health",
        "mcpUrl": "http://127.0.0.1:9091/mcp",
        "restartStrategy": "docker",
        "restartCommand": "docker",
        "restartArgs": ["restart", "local-mcp"],
        "fallbackRestartCommand": "node",
        "fallbackRestartArgs": [
            str(Path("infra", "mcp-watchdog", "servers", "local-mcp.js"))
        ],
    }


def test_local_restarts_and_remote_kubernetes_ownership(tmp_path: Path) -> None:
    _fixture(
        tmp_path,
        [
            {
                "name": "remote-mcp",
                "type": "http",
                "url": "https://mcp.example.com/mcp",
            },
            {"name": "local-mcp", "type": "http", "url": "http://127.0.0.1:9091/mcp"},
            {"name": "stdio-mcp", "type": "stdio"},
        ],
        [_proxy(), _docker()],
    )
    for path in [
        Path("Tools", "mcp-mtls-proxy", "proxy.js"),
        Path("infra", "mcp-watchdog", "servers", "local-mcp.js"),
    ]:
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("", encoding="utf-8")

    result = _run(tmp_path)

    assert result.returncode == 0, result.stderr
    summary = json.loads(result.stdout)
    assert summary["localPersistent"] == 2
    assert summary["remoteObserved"] == 0
    assert summary["httpConfigured"] == 2


def test_missing_restart_scripts_report_each_failure(tmp_path: Path) -> None:
    _fixture(tmp_path, [], [_proxy(), _docker()])

    result = _run(tmp_path)

    assert result.returncode != 0
    assert "Local MCP 'local-proxy' restart script does not exist" in result.stderr
    assert "Local MCP 'local-mcp' restart script does not exist" in result.stderr
    assert "property 'fallbackRestartCommand' cannot be found" not in result.stderr


def test_rejects_docker_restart_for_a_different_container(tmp_path: Path) -> None:
    entry = _docker()
    entry["restartArgs"] = ["restart", "another-container"]
    _fixture(tmp_path, [], [entry])
    target = tmp_path / "infra" / "mcp-watchdog" / "servers" / "local-mcp.js"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("", encoding="utf-8")

    result = _run(tmp_path)

    assert result.returncode != 0
    assert "invalid Docker restart mapping" in result.stderr


def test_missing_shared_notification_helper_fails_validation(tmp_path: Path) -> None:
    _fixture(tmp_path, [], [])
    (tmp_path / "infra" / "mcp-watchdog" / "mcp-notifications.ps1").unlink()

    result = _run(tmp_path)

    assert result.returncode != 0
    assert "mcp-notifications.ps1" in result.stderr


def test_default_repository_root_resolves_from_script_location(tmp_path: Path) -> None:
    _fixture(tmp_path, [], [])
    copied_script = tmp_path / "infra" / "mcp-watchdog" / SCRIPT.name
    shutil.copyfile(SCRIPT, copied_script)

    result = subprocess.run(
        [PWSH, "-NoProfile", "-File", str(copied_script)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=45,
    )

    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["status"] == "PASS"


def test_mixed_and_spoofed_local_urls_fail_closed(tmp_path: Path) -> None:
    mixed = _proxy()
    mixed["mcpUrl"] = "https://remote.example.com/mcp"
    spoofed = {
        "name": "spoofed",
        "healthUrl": "http://localhost.example.com/health",
        "mcpUrl": "",
    }
    _fixture(tmp_path, [], [mixed, spoofed])

    result = _run(tmp_path)

    assert result.returncode != 0
    assert "mixed-ownership MCP URL" in result.stderr
    assert "Remote MCP 'spoofed' must use an HTTPS health endpoint" in result.stderr


def test_duplicate_names_and_missing_local_coverage_are_reported(
    tmp_path: Path,
) -> None:
    _fixture(
        tmp_path,
        [{"name": "missing", "type": "http", "url": "http://127.0.0.1:9000/mcp"}],
        [_proxy(), _proxy()],
    )

    result = _run(tmp_path)

    assert result.returncode != 0
    assert "Duplicate watchdog server name 'local-proxy'" in result.stderr
    assert "Local HTTP MCP 'missing' is missing from mcp-servers.json" in result.stderr
