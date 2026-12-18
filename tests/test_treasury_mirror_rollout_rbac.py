from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RBAC = (
    ROOT
    / "deploy"
    / "k8s"
    / "mcp-runbook-executor"
    / "rbac-treasury-mirror-rollout.yaml"
)
WORKFLOW = ROOT / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"


def test_role_is_exactly_scoped_to_treasury_mirror_resources():
    role, binding = list(yaml.safe_load_all(RBAC.read_text()))

    assert role["kind"] == "Role"
    assert role["metadata"]["namespace"] == "default"
    assert binding["subjects"] == [
        {
            "kind": "ServiceAccount",
            "name": "mcp-runbook-executor-sa",
            "namespace": "korenet-copilot",
        }
    ]
    assert role["rules"] == [
        {
            "apiGroups": [""],
            "resources": ["configmaps"],
            "resourceNames": ["omega10-tos-config"],
            "verbs": ["get", "update", "patch"],
        },
        {
            "apiGroups": ["apps"],
            "resources": ["deployments"],
            "resourceNames": [
                "koretreasury",
                "omega10-treasury-os",
                "mcp-treasury-os",
            ],
            "verbs": ["get", "update", "patch", "watch"],
        },
    ]


def test_role_grants_no_create_delete_or_wildcard():
    role = list(yaml.safe_load_all(RBAC.read_text()))[0]

    assert all("create" not in rule["verbs"] for rule in role["rules"])
    assert all("delete" not in rule["verbs"] for rule in role["rules"])
    assert all("*" not in rule["verbs"] for rule in role["rules"])
    assert all("*" not in rule["resources"] for rule in role["rules"])


def test_bootstrap_applies_and_asserts_treasury_scope():
    workflow = WORKFLOW.read_text()

    assert (
        "kubectl apply -f deploy/k8s/mcp-runbook-executor/"
        "rbac-treasury-mirror-rollout.yaml" in workflow
    )
    for resource in (
        "configmap/omega10-tos-config",
        "deployment/koretreasury",
        "deployment/omega10-treasury-os",
        "deployment/mcp-treasury-os",
    ):
        assert f"kubectl auth can-i patch {resource}" in workflow
    assert "kubectl auth can-i delete configmap/omega10-tos-config" in workflow
    assert "kubectl auth can-i delete deployment/koretreasury" in workflow
