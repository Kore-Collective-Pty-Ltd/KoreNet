from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RBAC = ROOT / "deploy" / "k8s" / "mcp-runbook-executor" / "rbac-koreoracle-repair.yaml"
WORKFLOW = ROOT / ".github" / "workflows" / "runbook-executor-bootstrap-rollout.yml"


def test_koreoracle_repair_rbac_is_resource_name_scoped() -> None:
    text = RBAC.read_text(encoding="utf-8")
    assert 'resourceNames: ["korenet-akskoreneet-koreoracle", "koreoracle"]' in text
    assert 'resourceNames: ["mcp-koreoracle-config"]' in text
    assert 'resourceNames: ["mcp-koreoracle"]' in text
    assert 'verbs: ["get", "patch", "update"]' in text
    assert 'verbs: ["get"]' in text
    assert "create" not in text
    assert "delete" not in text


def test_phase0_applies_and_bounds_koreoracle_repair_rbac() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert (
        "kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-koreoracle-repair.yaml"
        in text
    )
    assert "deployments.apps/korenet-akskoreneet-koreoracle-shadow" in text
    assert "deployments.apps/koreoracle-shadow" in text
    assert "configmaps/mcp-koreoracle-shadow" in text
