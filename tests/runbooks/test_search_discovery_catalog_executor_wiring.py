"""Static governance tests for Search catalog rollout executor wiring."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "Tools/runbook-executor/src/index.ts"
DOCKERFILE = ROOT / "Tools/runbook-executor/Dockerfile"
PAYLOAD_MANIFEST = ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt"
WORKFLOW = ROOT / ".github/workflows/runbook-executor-bootstrap-rollout.yml"
RBAC = ROOT / "deploy/k8s/mcp-runbook-executor/rbac-search-events.yaml"


def test_executor_registers_and_dispatches_gated_search_rollout():
    text = INDEX.read_text(encoding="utf-8")
    runbook_id = "RB-SEARCH-DISCOVERY-CATALOG-ROLLOUT-001"
    assert text.count(runbook_id) >= 2
    assert "RUNBOOK_DISABLE_SEARCH_DISCOVERY_CATALOG_ROLLOUT" in text
    assert "Scripts/rb_search_discovery_catalog_rollout_001.py" in text
    assert "setsCustomerVisible: true" in text
    assert "pnrPreflightRequired: true" in text
    assert "approvalEnvelopeRequired: true" in text


def test_executor_image_contains_search_rollout_assets():
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in text
    assert "COPY --from=payload-assembler /payload/ ./" in text
    payload = set(PAYLOAD_MANIFEST.read_text(encoding="utf-8").splitlines())
    for asset in (
        "Scripts/rb_search_discovery_catalog_rollout_001.py",
        "Scripts/rb_search_discovery_catalog_image_build_001.py",
        "services/search-events/searchevents/pipeline-project-discovery-catalog.json",
    ):
        assert f"{asset}|{asset}" in payload


def test_bootstrap_applies_and_verifies_least_privilege_search_rbac():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    rbac = RBAC.read_text(encoding="utf-8")
    assert "rbac-search-events.yaml" in workflow
    assert "deployments.apps/search-events" in workflow
    assert "create pods --subresource=portforward" in workflow
    assert "namespace: default" in rbac
    assert "name: mcp-runbook-executor-sa" in rbac
    assert 'resourceNames: ["search-events"]' in rbac
    assert 'verbs: ["get", "patch"]' in rbac


def test_bootstrap_verifies_live_search_runbook_registration():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "RB-SEARCH-DISCOVERY-CATALOG-ROLLOUT-001" in workflow
    assert "Search discovery catalog rollout runbook is not registered" in workflow
    assert "searchCatalog.executable !== true" in workflow
