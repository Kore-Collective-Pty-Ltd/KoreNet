from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
RBAC = REPO / "deploy" / "k8s" / "mcp-runbook-executor" / "rbac-platform-rollout.yaml"
BOOTSTRAP = REPO / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"


def test_platform_rollout_rbac_is_namespaced_and_watchdog_is_name_scoped() -> None:
    documents = list(yaml.safe_load_all(RBAC.read_text(encoding="utf-8")))
    roles = [document for document in documents if document["kind"] == "Role"]

    assert {role["metadata"]["namespace"] for role in roles} == {
        "korenet-copilot",
        "korenet",
    }
    watchdog = next(
        role for role in roles if role["metadata"]["namespace"] == "korenet"
    )
    assert all(
        rule.get("resourceNames") == ["korenet-akskoreneet-watchdog"]
        for rule in watchdog["rules"]
    )
    assert all("delete" not in rule["verbs"] for rule in watchdog["rules"])


def test_bootstrap_applies_and_verifies_control_plane_rbac() -> None:
    workflow = BOOTSTRAP.read_text(encoding="utf-8")

    assert (
        "kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-platform-rollout.yaml"
        in workflow
    )
    assert "auth can-i create deployments.apps" in workflow
    assert "auth can-i patch deployments.apps/korenet-platform" in workflow
    assert "auth can-i patch deployments.apps/korenet-akskoreneet-watchdog" in workflow
