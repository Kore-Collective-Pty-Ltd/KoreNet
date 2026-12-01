import shutil
import subprocess
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "Enable-FleetAgentInTenant.ps1"


@pytest.mark.parametrize("scenario,expected", [
    ("accepted", True), ("bad-request", False), ("conflict-unverified", False),
    ("wrong-version", False), ("read-failure", False), ("conflict-verified", True),
])
def test_install_requires_matching_graph_readback(scenario, expected):
    pwsh = shutil.which("pwsh")
    if not pwsh:
        pytest.skip("PowerShell 7 is required")
    command = r"""
param($ScriptPath, $Scenario, $Expected)
$ErrorActionPreference = 'Stop'
. $ScriptPath -Agent benjii-prime -ValidateOnly
function Invoke-MgGraphRequest {
    param($Method, $Uri, $Body, $ContentType)
    if ($Method -eq 'POST') {
        if ($Scenario -eq 'bad-request') { throw 'BadRequest' }
        if ($Scenario -like 'conflict-*') { throw 'Conflict' }
        return @{}
    }
    if ($Scenario -eq 'read-failure') { throw 'Unavailable' }
    $id = if ($Scenario -eq 'conflict-unverified') { 'other-app' } else { 'app-1' }
    $version = if ($Scenario -eq 'wrong-version') { '1.0.0' } else { '2.0.0' }
    return @{ value = @(@{ teamsApp = @{ id = $id }; teamsAppDefinition = @{ version = $version } }) }
}
$result = Install-AppForUser -TeamsAppId app-1 -Upn 'test@example.invalid' -ExpectedVersion '2.0.0'
if ($result -ne [bool]::Parse($Expected)) { throw 'Installation verification outcome mismatch' }
"""
    result = subprocess.run(
        [pwsh, "-NoProfile", "-NonInteractive", "-Command", "& {" + command + "}",
         str(SCRIPT), scenario, str(expected)], capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("scenario,expected_code", [
    ("exact", 0), ("wrong-id", 1), ("wrong-version", 1), ("unpublished", 1),
    ("duplicate-id", 1), ("wrong-tenant", 1),
])
def test_catalog_verifies_exact_identity_version_and_tenant(tmp_path, scenario, expected_code):
    pwsh = shutil.which("pwsh")
    if not pwsh:
        pytest.skip("PowerShell 7 is required")
    identity = "8d24ea6f-a117-424c-88e9-1cbf04b67cd3"
    tenant = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
    manifests = tmp_path / "manifests"
    agent = manifests / "benjii-prime"
    agent.mkdir(parents=True)
    (agent / "manifest.json").write_text(json.dumps({"id": identity, "version": "77777.7.8", "name": {"short": "Benjii Prime"}}))
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps({"agentCount": 1, "agents": [{"folder": "benjii-prime", "botId": identity}]}))
    app = {"id": "catalog-1", "externalId": "other-id" if scenario == "wrong-id" else identity,
           "displayName": "Benjii Prime", "distributionMethod": "organization",
           "appDefinitions": [{"version": "90.0.0" if scenario == "wrong-version" else "77777.7.8",
                               "publishingState": "submitted" if scenario == "unpublished" else "published"}]}
    snapshot = tmp_path / "catalog.json"
    snapshot.write_text(json.dumps({"tenantId": "wrong" if scenario == "wrong-tenant" else tenant,
                                    "apps": [app, app] if scenario == "duplicate-id" else [app]}))
    result = subprocess.run([pwsh, "-NoProfile", "-NonInteractive", "-File",
        str(ROOT / "Scripts" / "Verify-FleetAgentsPublished.ps1"), "-ManifestRoot", str(manifests),
        "-RegistryPath", str(registry), "-CatalogSnapshot", str(snapshot)], capture_output=True, text=True, check=False)
    assert result.returncode == expected_code, result.stdout + result.stderr
    if scenario == "exact":
        report = json.loads(result.stdout)
        assert report["Mode"] == "SUPPLIED_SNAPSHOT_NOT_LIVE_PROOF"
        assert not report["InstallationVerified"] and not report["FoundryVerified"]