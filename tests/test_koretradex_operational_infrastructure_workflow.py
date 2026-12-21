from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "koretradex-operational-infrastructure.yml"
SPEC = ROOT / "config" / "runbooks" / "RB-KORETRADEX-INFRA-PROVISION-001.yaml"
BICEP = ROOT / "infra" / "bicep" / "koretradex-operational-infrastructure.bicep"


def test_workflow_is_oidc_pnr_and_confirmation_gated():
    text = WORKFLOW.read_text(encoding="utf-8")
    parsed = yaml.safe_load(text)
    assert parsed
    assert "CONFIRM RUNBOOK EXECUTION: RB-KORETRADEX-INFRA-PROVISION-001" in text
    assert "SENTINEL_BEARER" in text
    assert "killSwitchArmed" in text
    assert "vars.AZURE_CLIENT_ID" in text
    assert "vars.AZURE_TENANT_ID" in text
    assert "vars.AZURE_SUBSCRIPTION_ID" in text
    assert "secrets.AZURE_" not in text
    assert "az deployment group what-if" in text
    assert "az deployment group create" in text
    assert "az role assignment list" in text


def test_infrastructure_is_isolated_and_hands_identity_to_rollout():
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    bicep = BICEP.read_text(encoding="utf-8")
    assert spec["contract"]["movesMoney"] is False
    assert spec["resources"]["deleteResources"] is False
    assert "korenet-koretradex-mi" in bicep
    assert "korenet-trade-events" in bicep
    assert "system:serviceaccount:${kubernetesNamespace}:${serviceAccountName}" in bicep
    assert "output tradingIdentityClientId" in bicep
    assert "identityClientId" in WORKFLOW.read_text(encoding="utf-8")