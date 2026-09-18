from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RBAC = ROOT / "deploy/k8s/mcp-runbook-executor/rbac-korebank-payroll-release.yaml"
BOOTSTRAP = ROOT / ".github/workflows/runbook-executor-bootstrap-rollout.yml"


def test_release_rbac_is_namespace_scoped_and_fixed_target() -> None:
    documents = [item for item in yaml.safe_load_all(RBAC.read_text("utf-8")) if item]
    roles = [item for item in documents if item["kind"] == "Role"]
    bindings = [item for item in documents if item["kind"] == "RoleBinding"]

    assert {item["metadata"]["namespace"] for item in roles} == {
        "argocd",
        "default",
        "korenet",
        "korenet-umbrella",
    }
    assert len(bindings) == 4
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
    deployment_rules = [
        rule
        for role in roles
        for rule in role["rules"]
        if "deployments" in rule["resources"]
    ]
    assert all("resourceNames" in rule for rule in deployment_rules)
    assert not any(
        "*" in rule.get("verbs", []) for role in roles for rule in role["rules"]
    )
    argo = next(role for role in roles if role["metadata"]["namespace"] == "argocd")
    assert argo["rules"] == [
        {
            "apiGroups": ["argoproj.io"],
            "resources": ["applications"],
            "resourceNames": ["korenet-akskoreneet"],
            "verbs": ["get"],
        }
    ]


def test_bootstrap_applies_and_verifies_release_rbac() -> None:
    workflow = BOOTSTRAP.read_text("utf-8")

    assert (
        "kubectl apply -f deploy/k8s/mcp-runbook-executor/"
        "rbac-korebank-payroll-release.yaml"
    ) in workflow
    for permission in (
        "get services/compliance-dashboard",
        "delete ingresses.networking.k8s.io/kma",
        "delete ingresses.networking.k8s.io/korenet-akskoreneet-compliance",
        "get applications.argoproj.io/korenet-akskoreneet",
    ):
        assert f"kubectl auth can-i {permission}" in workflow


def test_bootstrap_checks_payroll_ownership_read_permissions() -> None:
        workflow = yaml.safe_load(BOOTSTRAP.read_text("utf-8"))
        scripts = [
                step.get("run", "")
                for job in workflow["jobs"].values()
                for step in job.get("steps", [])
        ]
        expected = '''for payroll_namespace in default korenet; do
    for payroll_resource in pods replicasets.apps; do
        test "$(kubectl auth can-i list "${payroll_resource}" \\
            --as=system:serviceaccount:${NAMESPACE}:mcp-runbook-executor-sa \\
            -n "${payroll_namespace}")" = "yes"
    done
done'''
        expected_lines = "\n".join(line.strip() for line in expected.splitlines())
        assert any(
                expected_lines in "\n".join(line.strip() for line in script.splitlines())
                for script in scripts
        )
