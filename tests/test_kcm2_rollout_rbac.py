from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "deploy/k8s/mcp-runbook-executor/rbac-kcm2-cardportal-rollout.yaml"


def test_kcm2_rollout_rbac_is_limited_to_cardportal_deployment() -> None:
    documents = list(yaml.safe_load_all(MANIFEST.read_text(encoding="utf-8")))
    role, binding = documents

    assert role["kind"] == "Role"
    assert role["metadata"]["namespace"] == "default"
    assert role["rules"] == [
        {
            "apiGroups": ["apps"],
            "resources": ["deployments"],
            "resourceNames": ["cardportal"],
            "verbs": ["get", "patch", "watch"],
        }
    ]
    assert binding["kind"] == "RoleBinding"
    assert binding["subjects"] == [
        {
            "kind": "ServiceAccount",
            "name": "mcp-runbook-executor-sa",
            "namespace": "korenet-copilot",
        }
    ]
    assert binding["roleRef"]["name"] == role["metadata"]["name"]