from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "Infrastructure/helm/korenet-umbrella/charts/teams-approval-integration"
DEPLOYMENT = CHART / "templates/deployment.yaml"
WORKFLOW = ROOT / ".github/workflows/deploy-teams-approval-integration.yml"


def test_teams_approval_uses_canonical_graph_keys() -> None:
    deployment = DEPLOYMENT.read_text(encoding="utf-8")

    assert "azure.workload.identity/use" not in deployment
    for key in (
        "MicrosoftGraph__TenantId",
        "MicrosoftGraph__ClientId",
        "MicrosoftGraph__ClientSecret",
    ):
        assert f"key: {key}" in deployment

    assert "key: azure-client-secret" not in deployment


def test_teams_approval_workflow_health_check_fails_closed() -> None:
    workflow_text = WORKFLOW.read_text(encoding="utf-8")
    workflow = yaml.safe_load(workflow_text)
    steps = workflow["jobs"]["deploy"]["steps"]
    health_step = next(step for step in steps if step["name"] == "Health Check")

    assert "curl -sf" in health_step["run"]
    assert "WARNING: Health check failed" not in health_step["run"]