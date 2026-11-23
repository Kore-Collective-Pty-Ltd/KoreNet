from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
RBAC = ROOT / "deploy/k8s/mcp-runbook-executor/rbac-korevaults-rollout.yaml"
BOOTSTRAP = ROOT / ".github/workflows/runbook-executor-bootstrap-rollout.yml"


def test_korevaults_rollout_rbac_is_scoped_and_bootstrapped():
    role, binding = list(yaml.safe_load_all(RBAC.read_text(encoding="utf-8")))
    rules = role["rules"]

    assert role["metadata"]["namespace"] == "korenet-copilot"
    assert binding["subjects"] == [
        {
            "kind": "ServiceAccount",
            "name": "mcp-runbook-executor-sa",
            "namespace": "korenet-copilot",
        }
    ]
    assert binding["roleRef"]["name"] == role["metadata"]["name"]

    create_rules = [rule for rule in rules if "create" in rule["verbs"]]
    assert {(rule["apiGroups"][0], rule["resources"][0]) for rule in create_rules} == {
        ("policy", "poddisruptionbudgets"),
        ("cert-manager.io", "certificates"),
    }
    assert all(set(rule["verbs"]) == {"create"} for rule in create_rules)

    named = {
        (rule["apiGroups"][0], rule["resources"][0]): set(rule["resourceNames"])
        for rule in rules
        if "resourceNames" in rule
    }
    assert named == {
        ("apps", "deployments"): {"mcp-korevaults"},
        ("", "services"): {"mcp-korevaults"},
        ("networking.k8s.io", "ingresses"): {"mcp-korevaults"},
        ("policy", "poddisruptionbudgets"): {"mcp-korevaults"},
        ("cert-manager.io", "certificates"): {"mcp-korevaults-client"},
    }
    assert all(
        set(rule["verbs"]) == {"get", "update", "patch", "delete"}
        for rule in rules
        if "resourceNames" in rule
    )

    text = RBAC.read_text(encoding="utf-8")
    assert "secrets" not in text
    assert "pods" not in text
    assert "ClusterRole" not in text
    assert "mcp-eventbus-sa" not in text
    assert "rbac-korevaults-rollout.yaml" in BOOTSTRAP.read_text(encoding="utf-8")