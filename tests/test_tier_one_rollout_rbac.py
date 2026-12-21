from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RBAC = ROOT / "deploy/k8s/mcp-runbook-executor/rbac-tier-one-trading-rollout.yaml"
TIER_ONE = ROOT / "deploy/k8s/tier-one-trading/deployment.yaml"
WORKFLOW = ROOT / ".github/workflows/runbook-executor-bootstrap-rollout.yml"


def test_tier_one_network_policy_access_is_exact_name_and_namespace() -> None:
    documents = [
        document for document in yaml.safe_load_all(RBAC.read_text()) if document
    ]
    role = next(
        document
        for document in documents
        if document["kind"] == "Role"
        and document["metadata"]["name"] == "tier-one-trading-networkpolicy-executor"
    )
    binding = next(
        document
        for document in documents
        if document["kind"] == "RoleBinding"
        and document["metadata"]["name"] == "tier-one-trading-networkpolicy-executor"
    )

    assert role["metadata"]["namespace"] == "korenet"
    assert role["rules"] == [
        {
            "apiGroups": ["networking.k8s.io"],
            "resources": ["networkpolicies"],
            "resourceNames": ["allow-tier-one-trading-to-koreoracle"],
            "verbs": ["get", "update", "patch"],
        }
    ]
    assert binding["metadata"]["namespace"] == "korenet"
    assert binding["subjects"] == [
        {
            "kind": "ServiceAccount",
            "name": "mcp-runbook-executor-sa",
            "namespace": "korenet-copilot",
        }
    ]
    assert binding["roleRef"]["name"] == role["metadata"]["name"]


def test_phase_zero_asserts_positive_and_negative_network_policy_access() -> None:
    workflow = WORKFLOW.read_text()

    assert "patch networkpolicy/allow-tier-one-trading-to-koreoracle" in workflow
    assert "create networkpolicies.networking.k8s.io" in workflow
    assert "delete networkpolicy/allow-tier-one-trading-to-koreoracle" in workflow
    assert '-n korenet)" = "yes"' in workflow
    assert workflow.count('-n korenet)" = "no"') >= 2


def test_phase_zero_bootstraps_the_exact_reviewed_network_policy() -> None:
    rbac_documents = [
        document for document in yaml.safe_load_all(RBAC.read_text()) if document
    ]
    tier_one_documents = [
        document for document in yaml.safe_load_all(TIER_ONE.read_text()) if document
    ]
    bootstrap_policy = next(
        document for document in rbac_documents if document["kind"] == "NetworkPolicy"
    )
    reviewed_policy = next(
        document
        for document in tier_one_documents
        if document["kind"] == "NetworkPolicy"
    )

    assert bootstrap_policy == reviewed_policy
