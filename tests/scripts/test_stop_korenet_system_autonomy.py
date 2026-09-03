import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "Stop-KoreNetSystemAutonomy.ps1"
INVENTORY = ROOT / "config" / "governance" / "system-autonomy-identities.v1.json"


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
