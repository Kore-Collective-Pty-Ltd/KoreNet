from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RBAC = (
    ROOT
    / "deploy"
    / "k8s"
    / "mcp-runbook-executor"
    / "rbac-tier-one-trading-rollout.yaml"
)
WORKFLOW = ROOT / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"


def test_role_is_namespaced_and_resource_scoped():
    documents = list(yaml.safe_load_all(RBAC.read_text()))
    assert len(documents) == 5
    role, binding, network_role, network_binding, network_policy = documents
    assert network_role["kind"] == "Role"
    assert network_role["metadata"]["namespace"] == "korenet"
    assert network_role["rules"] == [
        {
            "apiGroups": ["networking.k8s.io"],
            "resources": ["networkpolicies"],
            "resourceNames": ["allow-tier-one-trading-to-koreoracle"],
            "verbs": ["get", "update", "patch"],
        }
    ]
    assert network_binding["kind"] == "RoleBinding"
    assert network_binding["metadata"]["namespace"] == "korenet"
    assert network_binding["subjects"] == binding["subjects"]
    assert network_binding["roleRef"] == {
        "apiGroup": "rbac.authorization.k8s.io",
        "kind": "Role",
        "name": network_role["metadata"]["name"],
    }
    assert network_policy["kind"] == "NetworkPolicy"
    assert network_policy["metadata"]["namespace"] == "korenet"
    assert network_policy["metadata"]["name"] == "allow-tier-one-trading-to-koreoracle"
    assert network_policy["spec"]["ingress"] == [
        {
            "from": [
                {
                    "namespaceSelector": {
                        "matchLabels": {"kubernetes.io/metadata.name": "default"}
                    },
                    "podSelector": {
                        "matchLabels": {"app.kubernetes.io/name": "tier-one-trading"}
                    },
                }
            ],
            "ports": [{"protocol": "TCP", "port": 8080}],
        }
    ]

    assert role["kind"] == "Role"
    assert role["metadata"]["namespace"] == "default"
    assert binding["subjects"] == [
        {
            "kind": "ServiceAccount",
            "name": "mcp-runbook-executor-sa",
            "namespace": "korenet-copilot",
        }
    ]
    resources = {resource for rule in role["rules"] for resource in rule["resources"]}
    assert resources == {
        "serviceaccounts",
        "services",
        "configmaps",
        "deployments",
        "ingresses",
        "secretproviderclasses",
    }
    assert all("*" not in rule["verbs"] for rule in role["rules"])
    assert all("*" not in rule["resources"] for rule in role["rules"])


def test_existing_resource_mutations_are_name_restricted():
    role = list(yaml.safe_load_all(RBAC.read_text()))[0]
    named_rules = [rule for rule in role["rules"] if "resourceNames" in rule]

    assert {name for rule in named_rules for name in rule["resourceNames"]} == {
        "tier-one-trading",
        "tier-one-trading-upstreams",
        "tier-one-trading-keyvault",
        "korenet-trading",
        "koretradex",
    }
    assert all("create" not in rule["verbs"] for rule in named_rules)


def test_bootstrap_applies_and_verifies_tier_one_scope():
    workflow = WORKFLOW.read_text()

    assert (
        "kubectl apply -f deploy/k8s/mcp-runbook-executor/"
        "rbac-tier-one-trading-rollout.yaml" in workflow
    )
    for resource in (
        "serviceaccounts",
        "services",
        "deployments.apps",
        "secretproviderclasses.secrets-store.csi.x-k8s.io",
    ):
        assert f"kubectl auth can-i create {resource}" in workflow
    for resource in (
        "deployment/tier-one-trading",
        "secretproviderclass/tier-one-trading-keyvault",
        "ingress/korenet-trading",
        "ingress/koretradex",
    ):
        assert f"kubectl auth can-i patch {resource}" in workflow
