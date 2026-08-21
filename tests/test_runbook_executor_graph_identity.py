import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "Scripts" / "rb_runbook_executor_graph_identity_001.py"
WORKFLOW = ROOT / ".github" / "workflows" / "runbook-executor-graph-identity.yml"
SPEC_FILE = ROOT / "config" / "runbooks" / "RB-RUNBOOK-EXECUTOR-GRAPH-IDENTITY-001.yaml"
KOREORACLE = ROOT / "Scripts" / "rb_koreoracle_repair_001.py"
SPEC = importlib.util.spec_from_file_location("graph_identity", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_contract_is_fixed_and_least_scope():
    assert MODULE.IDENTITY_NAME == "uami-runbook-executor-graph-korenet-prod"
    assert MODULE.FIC_SUBJECT == "system:serviceaccount:korenet-copilot:mcp-runbook-executor-sa"
    assert MODULE.GRAPH_ROLES == {
        "Application.ReadWrite.All": "1bfefb4e-e0b5-418b-a88f-73c46d2cc8e9",
        "AppRoleAssignment.ReadWrite.All": "06b708a9-e830-4db3-a914-8e69da51d44f",
    }
    assert MODULE.ENV_NAME == "KOREORACLE_GRAPH_CLIENT_ID"


def test_dry_run_does_not_mutate(monkeypatch):
    monkeypatch.setattr(
        MODULE,
        "az_json",
        lambda args, allow_not_found=False: (
            {"oidcIssuerProfile": {"issuerUrl": "https://issuer"}}
            if args[0] == "aks"
            else {"id": "graph-sp"}
        ),
    )
    monkeypatch.setattr(MODULE, "identity", lambda: None)
    monkeypatch.setattr(
        MODULE,
        "require_pnr",
        lambda: pytest.fail("dry-run must not call PNR"),
    )
    monkeypatch.setattr(
        MODULE,
        "run",
        lambda *args, **kwargs: pytest.fail("dry-run must not mutate"),
    )

    result = MODULE.execute("00000000-0000-4000-8000-000000000001", False)
    assert result["status"] == "DRY_RUN_VALIDATED"
    assert result["plan"]["graphRoles"] == sorted(MODULE.GRAPH_ROLES)


def test_main_emits_single_dry_run_status(monkeypatch, capsys):
    correlation_id = "00000000-0000-4000-8000-000000000001"
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "--correlation-id", correlation_id])
    monkeypatch.setattr(
        MODULE,
        "execute",
        lambda supplied, apply: {
            "status": "DRY_RUN_VALIDATED",
            "plan": {"identityName": MODULE.IDENTITY_NAME},
            "existing": False,
        },
    )

    assert MODULE.main() == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["status"] == "DRY_RUN_VALIDATED"
    assert receipt["correlationId"] == correlation_id
    assert receipt["plan"]["identityName"] == MODULE.IDENTITY_NAME


def test_verification_rejects_fic_drift(monkeypatch):
    monkeypatch.setattr(
        MODULE,
        "fic",
        lambda: {
            "issuer": "https://wrong",
            "subject": MODULE.FIC_SUBJECT,
            "audiences": ["api://AzureADTokenExchange"],
        },
    )
    with pytest.raises(MODULE.RunbookError, match="Federated credential"):
        MODULE.verify(
            {"clientId": "client", "principalId": "principal"},
            "https://issuer",
            "graph-sp",
        )


def test_workflow_and_spec_keep_confirmation_and_pnr_gate():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    workflow_document = yaml.safe_load(workflow)
    spec = yaml.safe_load(SPEC_FILE.read_text(encoding="utf-8"))
    assert MODULE.CONFIRMATION in workflow
    assert "PNR_PREFLIGHT_URL" in workflow
    assert "environment: production" in workflow
    assert "BOOTSTRAP_CLIENT_ID: ce73af7e-2cb0-4c3e-9fbe-13c72b9d3288" in workflow
    assert all("${{ runner.temp }}" not in value for value in workflow_document["env"].values())
    assert "${{ github.workspace }}/.azure-${{ github.run_id }}-${{ github.run_attempt }}" in workflow
    assert "ref: ${{ inputs.sourceSha }}" in workflow
    assert 'test "$(git rev-parse HEAD)" = "${SOURCE_SHA}"' in workflow
    assert "git fetch origin main" not in workflow
    assert spec["contract"]["changesRbac"] is True
    assert spec["contract"]["autoRollbackOnFailure"] is True


def test_koreoracle_requires_dedicated_identity():
    text = KOREORACLE.read_text(encoding="utf-8")
    assert 'GRAPH_CLIENT_ID_ENV = "KOREORACLE_GRAPH_CLIENT_ID"' in text
    assert "WorkloadIdentityCredential" in text
    assert "DefaultAzureCredential" not in text
