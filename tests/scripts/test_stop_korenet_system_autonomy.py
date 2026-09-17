import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "Stop-KoreNetSystemAutonomy.ps1"
INVENTORY = ROOT / "config" / "governance" / "system-autonomy-identities.v1.json"


@pytest.fixture(autouse=True)
def reject_azure_calls(monkeypatch, tmp_path):
    marker = tmp_path / "azure-was-called"
    if os.name == "nt":
        executable = tmp_path / "az.cmd"
        executable.write_text(
            f'@echo off\necho unexpected > "{marker}"\nexit /b 99\n', encoding="utf-8"
        )
    else:
        executable = tmp_path / "az"
        executable.write_text(
            f"#!/bin/sh\nprintf unexpected > '{marker}'\nexit 99\n", encoding="utf-8"
        )
        executable.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    yield
    assert not marker.exists(), "Validation must fail before invoking Azure CLI"


@pytest.mark.parametrize("workflow", ["ci.yml", "korenet-api-deploy.yml"])
def test_ci_provisions_powershell_before_tests(workflow):
    document = yaml.safe_load(
        (ROOT / ".github/workflows" / workflow).read_text(encoding="utf-8")
    )
    steps = document["jobs"]["test"]["steps"]
    setup = next(
        index
        for index, step in enumerate(steps)
        if step.get("run") == "bash Scripts/ensure_ci_powershell.sh"
    )
    tests = next(
        index for index, step in enumerate(steps) if step.get("name") == "Run tests"
    )
    assert setup < tests
    assert steps[setup]["shell"] == "bash"
    assert not steps[setup].get("continue-on-error", False)


def test_powershell_bootstrap_rejects_corrupt_archive(tmp_path):
    bash = (
        str(Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe")
        if os.name == "nt"
        else "/bin/bash"
    )
    environment = dict(os.environ)
    environment.update(
        RUNNER_TEMP=tmp_path.as_posix(),
        GITHUB_PATH=(tmp_path / "github-path").as_posix(),
    )
    harness = r"""
command() { if [[ "$*" == '-v pwsh' ]]; then return 1; fi; builtin command "$@"; }
uname() { if [[ "$1" == '-s' ]]; then printf Linux; else printf x86_64; fi; }
curl() { while [[ "$#" -gt 0 ]]; do if [[ "$1" == '--output' ]]; then printf corrupt > "$2"; return 0; fi; shift; done; return 1; }
tar() { touch "${RUNNER_TEMP}/unexpected-extraction"; return 1; }
export -f command uname curl tar
bash "$1"
"""
    result = subprocess.run(
        [
            bash,
            "-c",
            harness,
            "bootstrap-test",
            (ROOT / "Scripts/ensure_ci_powershell.sh").as_posix(),
        ],
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert not (tmp_path / "github-path").exists()
    assert not (tmp_path / "unexpected-extraction").exists()
    assert not list(tmp_path.glob("powershell.*"))


def run_script(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "pwsh",
            "-NoLogo",
            "-NoProfile",
            "-NonInteractive",
            "-File",
            str(SCRIPT),
            *arguments,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_inventory_declares_all_system_autonomy_surfaces() -> None:
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))

    assert inventory["schemaVersion"] == 1
    assert inventory["coverageComplete"] is False
    assert inventory["servicePrincipals"] == []
    assert set(inventory["unresolvedSurfaces"]) == {
        "aks-workload-identities",
        "azure-foundry-hosted-agents",
        "m365-copilot-agents",
        "teams-bot-applications",
        "github-actions-and-azure-devops-federated-identities",
        "app-service-functions-and-container-app-identities",
        "external-bank-and-third-party-automation-identities",
    }


def test_status_fails_before_azure_when_inventory_is_incomplete() -> None:
    result = run_script("-Mode", "Status", "-InventoryPath", str(INVENTORY))

    assert result.returncode != 0
    assert "coverageComplete must be true" in result.stderr


def test_stop_requires_reviewed_inventory_hash_before_azure(tmp_path: Path) -> None:
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    inventory["coverageComplete"] = True
    inventory["servicePrincipals"] = [
        {
            "objectId": "11111111-1111-1111-1111-111111111111",
            "appId": "22222222-2222-2222-2222-222222222222",
            "surface": "test",
        }
    ]
    inventory["unresolvedSurfaces"] = []
    complete_inventory = tmp_path / "complete.json"
    complete_inventory.write_text(json.dumps(inventory), encoding="utf-8")

    result = run_script("-Mode", "Stop", "-InventoryPath", str(complete_inventory))

    assert result.returncode != 0
    assert "requires -ExpectedInventorySha256" in result.stderr
