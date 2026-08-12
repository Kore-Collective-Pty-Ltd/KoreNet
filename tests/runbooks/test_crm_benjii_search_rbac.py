from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RBAC = (
    ROOT
    / "deploy"
    / "k8s"
    / "mcp-runbook-executor"
    / "rbac-crm-benjii-search-rollout.yaml"
)
BOOTSTRAP = ROOT / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"


def test_crm_rollout_rbac_is_default_namespace_and_service_account_scoped():
    role, binding = list(yaml.safe_load_all(RBAC.read_text(encoding="utf-8")))

    assert role["kind"] == "Role"
    assert role["metadata"]["namespace"] == "default"
    deployment_rule = next(
        rule for rule in role["rules"] if rule["resources"] == ["deployments"]
    )
    assert deployment_rule["resourceNames"] == ["crm-portal"]
    assert set(deployment_rule["verbs"]) == {"get", "update", "patch", "watch"}

    service_rule = next(
        rule for rule in role["rules"] if rule["resources"] == ["services", "endpoints"]
    )
    assert service_rule["resourceNames"] == ["crm-portal"]
    assert service_rule["verbs"] == ["get"]

    assert binding["kind"] == "RoleBinding"
    assert binding["metadata"]["namespace"] == "default"
    assert binding["subjects"] == [
        {
            "kind": "ServiceAccount",
            "name": "mcp-runbook-executor-sa",
            "namespace": "korenet-copilot",
        }
    ]
    assert binding["roleRef"]["name"] == role["metadata"]["name"]


def test_bootstrap_applies_and_verifies_crm_rollout_rbac():
    workflow = BOOTSTRAP.read_text(encoding="utf-8")

    assert "rbac-crm-benjii-search-rollout.yaml" in workflow
    for assertion in (
        "get deployment/crm-portal",
        "patch deployment/crm-portal",
        "watch deployment/crm-portal",
        "get service/crm-portal",
        "create pods --subresource=portforward",
    ):
        assert assertion in workflow
