from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
BICEP = ROOT / "infra/bicep/tier-one-trading-infrastructure.bicep"
WORKFLOW = ROOT / ".github/workflows/tier-one-trading-infrastructure.yml"
RUNBOOK = ROOT / "config/runbooks/RB-TIER-ONE-TRADING-INFRA-001.yaml"


def test_infrastructure_is_dedicated_and_least_privilege():
    content = BICEP.read_text()

    assert "korenet-tier-one-trading-mi" in content
    assert (
        "system:serviceaccount:${kubernetesNamespace}:${serviceAccountName}" in content
    )
    assert "Azure Service Bus Data Owner" not in content
    assert "serviceBusDataSenderRoleId" in content
    assert "keyVaultSecretsUserRoleId" in content
    for topic in (
        "quest-decision-log",
        "korenet-compliance-errors",
        "korenet-infrastructure-errors",
    ):
        assert topic in content


def test_workflow_enforces_confirmation_pnr_preview_and_receipt():
    workflow = WORKFLOW.read_text()
    runbook = yaml.safe_load(RUNBOOK.read_text())

    assert runbook["confirmationPhrase"] in workflow
    assert "killSwitchArmed" in workflow
    assert "az deployment group what-if" in workflow
    assert "az deployment group create" in workflow
    assert "tier-one-infrastructure-receipt.json" in workflow
