import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
CHART = REPO / "Infrastructure/helm/korenet-umbrella/charts/quest"


def test_quest_renders_required_dedicated_graph_references():
    helm = shutil.which("helm")
    if helm is None:
        pytest.skip("Helm is required for rendered Quest configuration verification")
    result = subprocess.run(
        [helm, "template", "korenet-akskoreneet", str(CHART), "--namespace", "korenet"],
        check=True,
        capture_output=True,
        text=True,
    )
    deployment = next(
        item for item in yaml.safe_load_all(result.stdout)
        if item and item.get("kind") == "Deployment"
    )
    container = next(
        item for item in deployment["spec"]["template"]["spec"]["containers"]
        if item["name"] == "quest"
    )
    environment = container["env"]
    for field in ("TenantId", "ClientId", "ClientSecret"):
        name = f"MicrosoftGraph__{field}"
        entries = [item for item in environment if item["name"] == name]
        assert entries == [{
            "name": name,
            "valueFrom": {"secretKeyRef": {"name": "korenet-secrets", "key": name}},
        }]
    assert next(item for item in environment if item["name"] == "ASPNETCORE_ENVIRONMENT")["value"] == "Production"