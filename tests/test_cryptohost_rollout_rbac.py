from pathlib import Path

import yaml


REPO = Path(__file__).resolve().parents[1]
RBAC = REPO / "deploy" / "k8s" / "mcp-runbook-executor" / "rbac-cryptohost-rollout.yaml"
WORKFLOW = REPO / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"


def test_cryptohost_rollout_role_is_exactly_scoped() -> None:
    role, binding = list(yaml.safe_load_all(RBAC.read_text(encoding="utf-8")))

    assert role["kind"] == "Role"
    assert role["metadata"] == {
        "name": "cryptohost-rollout-executor",
        "namespace": "default",
    }
    assert role["rules"] == [
        {
            "apiGroups": ["apps"],
            "resources": ["deployments"],
            "resourceNames": ["korenet-cryptohost"],
            "verbs": ["get", "patch", "watch"],
        }
    ]
    assert binding["subjects"] == [
        {
            "kind": "ServiceAccount",
            "name": "mcp-runbook-executor-sa",
            "namespace": "korenet-copilot",
        }
    ]
    assert binding["roleRef"]["name"] == "cryptohost-rollout-executor"


def test_bootstrap_applies_and_verifies_cryptohost_role() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-cryptohost-rollout.yaml" in workflow
    for verb in ("get", "patch", "watch"):
        assert f"auth can-i {verb} deployments.apps/korenet-cryptohost" in workflow