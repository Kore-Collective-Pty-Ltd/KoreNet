from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RBAC = (
    ROOT / "deploy" / "k8s" / "mcp-runbook-executor" / "abnamro-route-repair-rbac.yaml"
)
WORKFLOW = ROOT / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"


def _documents():
    return [
        document
        for document in yaml.safe_load_all(RBAC.read_text(encoding="utf-8"))
        if isinstance(document, dict)
    ]


def test_abnamro_rbac_is_bound_to_executor_service_account():
    documents = _documents()
    bindings = [
        document
        for document in documents
        if document["kind"] in {"RoleBinding", "ClusterRoleBinding"}
    ]

    assert len(documents) == 4
    assert len(bindings) == 2
    assert all(
        binding["subjects"]
        == [
            {
                "kind": "ServiceAccount",
                "name": "mcp-runbook-executor-sa",
                "namespace": "korenet-copilot",
            }
        ]
        for binding in bindings
    )


def test_abnamro_cluster_role_is_read_only_ingress_inventory():
    cluster_role = next(
        document for document in _documents() if document["kind"] == "ClusterRole"
    )

    assert cluster_role["rules"] == [
        {
            "apiGroups": ["networking.k8s.io"],
            "resources": ["ingresses"],
            "verbs": ["get", "list"],
        }
    ]


def test_abnamro_namespace_role_matches_runbook_operations():
    role = next(document for document in _documents() if document["kind"] == "Role")

    assert role["metadata"]["namespace"] == "korenet"
    assert role["rules"] == [
        {
            "apiGroups": ["discovery.k8s.io"],
            "resources": ["endpointslices"],
            "verbs": ["get", "list"],
        },
        {
            "apiGroups": ["networking.k8s.io"],
            "resources": ["ingresses"],
            "verbs": ["create"],
        },
        {
            "apiGroups": ["networking.k8s.io"],
            "resources": ["ingresses"],
            "resourceNames": ["abnamro-tenant"],
            "verbs": ["get", "update", "delete"],
        },
    ]


def test_bootstrap_applies_and_verifies_abnamro_rbac_and_valid_portforward_syntax():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert (
        "kubectl apply -f deploy/k8s/mcp-runbook-executor/abnamro-route-repair-rbac.yaml"
        in workflow
    )
    assert "kubectl auth can-i create pods --subresource=portforward" in workflow
    assert "kubectl auth can-i create pods/portforward" not in workflow
    assert "list ingresses.networking.k8s.io" in workflow
    assert "list endpointslices.discovery.k8s.io" in workflow
    assert "create ingresses.networking.k8s.io" in workflow
    assert "update ingress.networking.k8s.io/abnamro-tenant" in workflow
    assert "delete ingress.networking.k8s.io/abnamro-tenant" in workflow
