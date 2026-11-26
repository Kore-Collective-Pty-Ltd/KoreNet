from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "infra" / "mcp-watchdog" / "reconcile-all-servers.ps1"
PWSH = shutil.which("pwsh") or shutil.which("powershell")


def _write_fixture(root: Path, watchdog_servers: list[dict[str, object]]) -> None:
    (root / "Tools" / "mcp-churn-intelligence-server").mkdir(parents=True)
    (root / ".vscode").mkdir()
    (root / "infra" / "mcp-watchdog").mkdir(parents=True)
    (root / ".vscode" / "mcp.json").write_text(
        json.dumps(
            {
                "servers": {
                    "churn-intelligence-mcp": {
                        "type": "http",
                        "url": "https://mcp-churn-intelligence.korenet.cloud/mcp",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    (root / "infra" / "mcp-watchdog" / "mcp-servers.json").write_text(
        json.dumps({"servers": watchdog_servers}), encoding="utf-8"
    )


def _run_reconcile(
    root: Path, *, validate_only: bool = False
) -> subprocess.CompletedProcess[str]:
    assert PWSH is not None
    command = [PWSH, "-NoProfile", "-File", str(SCRIPT), "-RepoRoot", str(root)]
    if validate_only:
        command.append("-ValidateOnly")
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.skipif(PWSH is None, reason="PowerShell is required")
def test_preserves_existing_cluster_entry_without_adding_restart_commands(
    tmp_path: Path,
) -> None:
    _write_fixture(
        tmp_path,
        [
            {
                "name": "churn-intelligence-mcp",
                "description": "preserve me",
                "restartStrategy": "cluster-managed",
            }
        ],
    )

    registry_path = tmp_path / "infra" / "mcp-watchdog" / "mcp-servers.json"
    original = registry_path.read_bytes()
    first = _run_reconcile(tmp_path)
    assert first.returncode == 0, first.stderr
    assert registry_path.read_bytes() == original
    entry = json.loads(original)["servers"][0]
    assert entry["description"] == "preserve me"
    assert "restartCommand" not in entry
    assert "restartArgs" not in entry

    second = _run_reconcile(tmp_path)
    assert second.returncode == 0, second.stderr
    assert registry_path.read_bytes() == original


@pytest.mark.skipif(PWSH is None, reason="PowerShell is required")
def test_default_repository_root_resolves_from_script_location(tmp_path: Path) -> None:
    _write_fixture(tmp_path, [])
    copied_script = tmp_path / "infra" / "mcp-watchdog" / SCRIPT.name
    shutil.copyfile(SCRIPT, copied_script)

    result = subprocess.run(
        [PWSH, "-NoProfile", "-File", str(copied_script), "-ValidateOnly"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "Discovered 1 MCP server projects" in result.stdout


@pytest.mark.skipif(PWSH is None, reason="PowerShell is required")
def test_new_remote_server_is_added_to_picker_not_watchdog(tmp_path: Path) -> None:
    _write_fixture(tmp_path, [])
    (tmp_path / "Tools" / "mcp-payments-server").mkdir()
    registry_path = tmp_path / "infra" / "mcp-watchdog" / "mcp-servers.json"
    picker_path = tmp_path / ".vscode" / "mcp.json"
    original_registry = registry_path.read_bytes()

    first = _run_reconcile(tmp_path)

    assert first.returncode == 0, first.stderr
    assert registry_path.read_bytes() == original_registry
    assert json.loads(picker_path.read_text(encoding="utf-8-sig"))["servers"][
        "payments-mcp"
    ] == {
        "type": "http",
        "url": "https://mcp-payments.korenet.cloud/mcp",
    }
    first_picker = picker_path.read_bytes()
    second = _run_reconcile(tmp_path)
    assert second.returncode == 0, second.stderr
    assert picker_path.read_bytes() == first_picker
    assert registry_path.read_bytes() == original_registry


@pytest.mark.skipif(PWSH is None, reason="PowerShell is required")
def test_duplicate_watchdog_names_fail_without_writing(tmp_path: Path) -> None:
    duplicate = {"name": "churn-intelligence-mcp", "restartStrategy": "cluster-managed"}
    _write_fixture(tmp_path, [duplicate, duplicate.copy()])
    registry_path = tmp_path / "infra" / "mcp-watchdog" / "mcp-servers.json"
    before = registry_path.read_bytes()

    result = _run_reconcile(tmp_path)

    assert result.returncode != 0
    assert "duplicate server name" in (result.stdout + result.stderr)
    assert registry_path.read_bytes() == before


@pytest.mark.skipif(PWSH is None, reason="PowerShell is required")
def test_malformed_existing_entry_fails_without_writing(tmp_path: Path) -> None:
    _write_fixture(tmp_path, [{"name": "churn-intelligence-mcp"}])
    registry_path = tmp_path / "infra" / "mcp-watchdog" / "mcp-servers.json"
    before = registry_path.read_bytes()

    result = _run_reconcile(tmp_path)

    assert result.returncode != 0
    assert "restartStrategy" in (result.stdout + result.stderr)
    assert registry_path.read_bytes() == before


@pytest.mark.skipif(PWSH is None, reason="PowerShell is required")
def test_validate_only_reports_missing_picker_entry_without_writing(
    tmp_path: Path,
) -> None:
    _write_fixture(
        tmp_path,
        [
            {
                "name": "churn-intelligence-mcp",
                "restartStrategy": "cluster-managed",
            }
        ],
    )
    (tmp_path / "Tools" / "mcp-payments-server").mkdir()
    registry_path = tmp_path / "infra" / "mcp-watchdog" / "mcp-servers.json"
    picker_path = tmp_path / ".vscode" / "mcp.json"
    before = registry_path.read_bytes()
    picker_before = picker_path.read_bytes()

    result = _run_reconcile(tmp_path, validate_only=True)

    assert result.returncode != 0
    assert "Reconciliation drift detected" in (result.stdout + result.stderr)
    assert registry_path.read_bytes() == before
    assert picker_path.read_bytes() == picker_before
