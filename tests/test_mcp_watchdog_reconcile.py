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
def test_repairs_cluster_managed_restart_mapping_idempotently(tmp_path: Path) -> None:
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

    first = _run_reconcile(tmp_path)
    assert first.returncode == 0, first.stderr
    registry_path = tmp_path / "infra" / "mcp-watchdog" / "mcp-servers.json"
    first_bytes = registry_path.read_bytes()
    entry = json.loads(first_bytes)["servers"][0]
    assert entry["description"] == "preserve me"
    assert entry["restartCommand"] == "kubectl"
    assert entry["restartArgs"] == [
        "rollout",
        "restart",
        "deployment/omega40-churn-intelligence",
        "-n",
        "default",
    ]

    second = _run_reconcile(tmp_path)
    assert second.returncode == 0, second.stderr
    assert registry_path.read_bytes() == first_bytes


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
def test_validate_only_reports_repairable_drift_without_writing(tmp_path: Path) -> None:
    _write_fixture(
        tmp_path,
        [
            {
                "name": "churn-intelligence-mcp",
                "restartStrategy": "cluster-managed",
            }
        ],
    )
    registry_path = tmp_path / "infra" / "mcp-watchdog" / "mcp-servers.json"
    before = registry_path.read_bytes()

    result = _run_reconcile(tmp_path, validate_only=True)

    assert result.returncode != 0
    assert "Reconciliation drift detected" in (result.stdout + result.stderr)
    assert registry_path.read_bytes() == before