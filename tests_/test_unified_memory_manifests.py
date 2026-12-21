from pathlib import Path

import yaml


ROOT = Path(__file__).parents[1]


def load(path):
    return [item for item in yaml.safe_load_all((ROOT / path).read_text()) if item]


def test_vectormesh_is_stateless_read_projection_with_three_replicas():
    source = (ROOT / "Tools/mcp-vectormesh-server/src/index.ts").read_text()
    deployment = next(
        item for item in load("Infrastructure/k8s/mcp-vectormesh-deployment.yaml")
        if item["kind"] == "Deployment"
    )

    assert "sessionIdGenerator: undefined" in source
    assert "new Map<string, StatefulMcpSession>" not in source
    assert deployment["spec"]["replicas"] == 3
    assert "@sha256:${VECTORMESH_IMAGE_DIGEST}" in deployment["spec"]["template"]["spec"]["containers"][0]["image"]


def test_memory_mcp_is_stateless_and_preserves_two_replicas_during_disruption():
    source = (ROOT / "Tools/mcp-memory-server/src/index.ts").read_text()
    documents = load("deploy/k8s/mcp-brain-layer.yaml")
    deployment = next(item for item in documents if item["kind"] == "Deployment" and item["metadata"]["name"] == "mcp-memory")
    budget = next(item for item in documents if item["kind"] == "PodDisruptionBudget" and item["metadata"]["name"] == "mcp-memory")

    assert "sessionIdGenerator: undefined" in source
    assert "new Map<string, StatefulMcpSession>" not in source
    assert deployment["spec"]["replicas"] == 3
    assert budget["spec"]["minAvailable"] == 2