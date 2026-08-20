from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "mcp-github-hpa-rollout.yml"
MANIFEST = ROOT / "deploy" / "k8s" / "mcp-github" / "hpa.yaml"


def test_workflow_is_exact_target_and_confirmation_gated() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "CONFIRM RUNBOOK EXECUTION: RB-MCP-GITHUB-HPA-ROLLOUT-001" in workflow
    assert "f55f5fd6be4968456a881d7ccc16946694716fa094eb0351bd683035c02f7a93" in workflow
    assert "deploy/k8s/mcp-github/hpa.yaml" in workflow
    assert "Verify PNR armed and kill-switch clear" in workflow
    assert "kubectl apply --dry-run=server" in workflow
    assert "githubAppAuthenticated" in workflow
    assert "delete hpa" in workflow


def test_hpa_has_bounded_cpu_scaling_contract() -> None:
    manifest = MANIFEST.read_text(encoding="utf-8")

    assert "apiVersion: autoscaling/v2" in manifest
    assert "name: mcp-github" in manifest
    assert "minReplicas: 2" in manifest
    assert "maxReplicas: 6" in manifest
    assert "averageUtilization: 70" in manifest