from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "deploy/k8s/mcp-runbook-executor/rbac-api-redis-verification.yaml"
WORKFLOW = ROOT / ".github/workflows/runbook-executor-bootstrap-rollout.yml"


def test_redis_read_grants_are_exact_and_bound_to_executor():
    role, binding, cluster_role, cluster_binding = list(
        yaml.safe_load_all(MANIFEST.read_text(encoding="utf-8"))
    )
    assert role["kind"] == "Role"
    assert role["metadata"]["namespace"] == "default"
    assert role["rules"] == [{
        "apiGroups": [""], "resources": ["services/proxy"],
        "resourceNames": ["korenet-api:8080"], "verbs": ["get"],
    }]
    assert cluster_role["kind"] == "ClusterRole"
    assert cluster_role["rules"] == [{
        "apiGroups": [""], "resources": ["namespaces"],
        "resourceNames": ["kube-system"], "verbs": ["get"],
    }]
    for grant, attached in [(role, binding), (cluster_role, cluster_binding)]:
        assert attached["kind"] == grant["kind"] + "Binding"
        assert attached["subjects"] == [{
            "kind": "ServiceAccount", "name": "mcp-runbook-executor-sa",
            "namespace": "korenet-copilot",
        }]
        assert attached["roleRef"] == {
            "apiGroup": "rbac.authorization.k8s.io", "kind": grant["kind"],
            "name": grant["metadata"]["name"],
        }
    assert binding["metadata"]["namespace"] == "default"
    assert "namespace" not in cluster_binding["metadata"]


def test_redis_grants_require_explicit_opt_in_after_confirmation_and_pnr():
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    trigger = workflow.get("on", workflow.get(True))
    selection = trigger["workflow_dispatch"]["inputs"]["installReviewedRedisReadGrants"]
    assert selection["type"] == "boolean"
    assert selection["default"] is False
    steps = workflow["jobs"]["rollout"]["steps"]
    grant_steps = [step for step in steps if MANIFEST.name in step.get("run", "")]
    assert len(grant_steps) == 1
    step = grant_steps[0]
    assert step["if"] == "${{ inputs.installReviewedRedisReadGrants == true }}"
    names = [item.get("name") for item in steps]
    assert names.index("Validate immutable image and bootstrap confirmation") < steps.index(step)
    assert names.index("Verify PNR armed and kill-switch clear") < steps.index(step)
    commands = step["run"]
    assert commands.index("--dry-run=server") < commands.index("kubectl apply -f")
    assert "get namespace/kube-system" in commands
    assert "get service/korenet-api:8080 --subresource=proxy" in commands
    assert "RUNBOOK_DISABLE_API_REDIS_ALIAS_RECONCILE" not in commands