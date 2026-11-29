"""Focused governance tests for the KorePulse build-only contract."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/korepulse-image-build.yml"
SCRIPT = ROOT / "Scripts/rb_korepulse_image_build_001.py"
SPEC = ROOT / "config/runbooks/RB-KOREPULSE-IMAGE-BUILD-001.yaml"
PROJECT = ROOT / "KorePulse.Module/KorePulse.Module.csproj"
PACKAGE_LOCK = ROOT / "KorePulse.Module/packages.lock.json"
RAILSYNC_PROJECT = ROOT / "RailSync.Module/RailSync.Module.csproj"
RAILSYNC_PACKAGE_LOCK = ROOT / "RailSync.Module/packages.lock.json"
FABRIC_PACKAGE_LOCK = ROOT / "Fabric.Data/packages.lock.json"


def load_script():
    sys.path.insert(0, str(ROOT / "Scripts"))
    spec = importlib.util.spec_from_file_location(
        "rb_korepulse_image_build_001", SCRIPT
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_workflow_is_manual_exact_main_build_only_and_oidc_bound():
    text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)

    assert "workflow_dispatch" in workflow[True]
    assert "push" not in workflow[True]
    assert workflow["permissions"] == {"contents": "read", "id-token": "write"}
    assert "client-id: ${{ vars.AZURE_CLIENT_ID }}" in text
    assert "tenant-id: ${{ vars.AZURE_TENANT_ID }}" in text
    assert "subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}" in text
    assert "secrets.AZURE_" not in text
    assert 'test "${SOURCE_SHA}" = "$(git rev-parse origin/main)"' in text
    assert "uses: actions/setup-dotnet@v4" in text
    assert "dotnet-version: 10.0.x" in text
    assert text.index("uses: actions/setup-dotnet@v4") < text.index(
        "dotnet restore KorePulse.Module/KorePulse.Module.csproj --locked-mode"
    )
    assert (
        "dotnet restore KorePulse.Module/KorePulse.Module.csproj --locked-mode" in text
    )
    assert "dotnet build KorePulse.Module/KorePulse.Module.csproj" in text
    assert "--file KorePulse.Module/Dockerfile" in text
    assert '--image "korepulse:${SOURCE_SHA}"' in text
    assert "uses: aquasecurity/trivy-action@v0.36.0" in text
    assert "image-ref: '${{ env.REGISTRY }}/korepulse:${{ env.SOURCE_SHA }}'" in text
    assert "severity: HIGH,CRITICAL" in text
    assert text.index('az acr login --name "${ACR_NAME}"') < text.index(
        "uses: aquasecurity/trivy-action@v0.36.0"
    )
    assert text.index("uses: aquasecurity/trivy-action@v0.36.0") < text.index(
        "Resolve immutable digest and emit receipt"
    )
    assert "kubectl" not in text
    assert "helm " not in text
    assert '"deploymentPerformed": False' in text


def test_korepulse_dependencies_remain_on_remediated_versions():
    project = PROJECT.read_text(encoding="utf-8")
    dependencies = json.loads(PACKAGE_LOCK.read_text(encoding="utf-8"))["dependencies"][
        "net10.0"
    ]
    expected = {
        "Microsoft.AspNetCore.OpenApi": "10.0.11",
        "Microsoft.AspNetCore.SignalR.Protocols.MessagePack": "10.0.11",
        "MessagePack": "2.5.302",
        "Microsoft.OpenApi": "2.7.5",
    }

    for package, version in expected.items():
        assert f'PackageReference Include="{package}" Version="{version}"' in project
        assert dependencies[package]["resolved"] == version


def test_referenced_railsync_graph_uses_fixed_openapi_version():
    railsync_project = RAILSYNC_PROJECT.read_text(encoding="utf-8")
    railsync_dependencies = json.loads(
        RAILSYNC_PACKAGE_LOCK.read_text(encoding="utf-8")
    )["dependencies"]["net10.0"]
    fabric_dependencies = json.loads(FABRIC_PACKAGE_LOCK.read_text(encoding="utf-8"))[
        "dependencies"
    ]["net10.0"]
    korepulse_dependencies = json.loads(PACKAGE_LOCK.read_text(encoding="utf-8"))[
        "dependencies"
    ]["net10.0"]

    assert (
        'PackageReference Include="Microsoft.OpenApi" Version="2.7.5"'
        in railsync_project
    )
    assert railsync_dependencies["Microsoft.OpenApi"]["resolved"] == "2.7.5"
    assert fabric_dependencies["railsync.contracts"]["type"] == "Project"
    assert "railsync.module" not in fabric_dependencies
    assert "Microsoft.OpenApi" not in fabric_dependencies
    assert "railsync.module" not in korepulse_dependencies
    assert korepulse_dependencies["railsync.contracts"]["type"] == "Project"
    assert korepulse_dependencies["Microsoft.OpenApi"]["type"] == "Direct"
    assert korepulse_dependencies["Microsoft.OpenApi"]["resolved"] == "2.7.5"


def test_receipt_python_compiles_and_emits_exact_digest_contract():
    module = load_script()
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    step = next(
        item
        for item in workflow["jobs"]["build-only"]["steps"]
        if item.get("name") == "Resolve immutable digest and emit receipt"
    )
    _, tail = step["run"].split("python - <<'PY'\n", 1)
    embedded, _ = tail.split("\nPY\n", 1)
    compile(embedded, "korepulse-image-build-receipt", "exec")
    assert "f\"{os.environ['REGISTRY']}/korepulse@\"" in embedded
    assert module.IMAGE_RE.fullmatch(
        "korenetsacr.azurecr.io/korepulse@sha256:" + ("a" * 64)
    )


def test_handler_defaults_to_dry_run_and_binds_execution_intent(monkeypatch, capsys):
    module = load_script()
    correlation_id = "123e4567-e89b-42d3-a456-426614174000"
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", module.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", correlation_id)
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "sourceSha": "a" * 40,
                "executionIntentObject": {
                    "runbookId": module.RUNBOOK_ID,
                    "movesMoney": False,
                },
            }
        ),
    )

    assert module.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["mode"] == "DRY_RUN"
    assert result["deploymentPerformed"] is False
    assert result["movesMoney"] is False


def test_handler_rejects_unbound_intent(monkeypatch):
    module = load_script()
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "sourceSha": "a" * 40,
                "executionIntentObject": {
                    "runbookId": "RB-SOMETHING-ELSE",
                    "movesMoney": False,
                },
            }
        ),
    )

    try:
        module.load_parameters()
    except module.RunbookError as error:
        assert "bind the build runbook" in str(error)
    else:
        raise AssertionError("unbound execution intent was accepted")


def test_spec_requires_all_governed_build_gates():
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    contract = spec["contract"]

    assert contract["movesMoney"] is False
    assert contract["deploysResources"] is False
    assert contract["sourceMustEqualMainHead"] is True
    assert contract["pnrPreflightRequired"] is True
    assert contract["approvalEnvelopeRequired"] is True
    assert contract["confirmationPhraseRequired"] is True
    assert contract["executionIntentRequired"] is True
    # owner-directive-2026-11-22 amended this runbook to live-production
    # posture (79443ce60c); the contract must carry that amendment explicitly.
    assert contract["dryRunByDefault"] is False
    assert contract["amendedBy"] == "owner-directive-2026-11-22"
    assert contract["executablePosture"] == "live-production"
