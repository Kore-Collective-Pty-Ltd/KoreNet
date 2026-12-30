"""Keep the read-only bridge on the same service as the KoreNet API."""

import json
import runpy
from pathlib import Path
from urllib.parse import urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_bridge_mcp_uses_the_helm_http_service():
    script = ROOT / "Scripts/scaffold_readonly_mcp_servers.py"
    service = runpy.run_path(str(script))["SERVICES"]["korebridge"]
    descriptor = ROOT / "Tools/mcp-korebridge-server/src/tools.json"
    tools = json.loads(descriptor.read_text(encoding="utf-8"))
    fleet = ROOT / "deploy/k8s/mcp-readonly-fleet.yaml"
    with fleet.open(encoding="utf-8") as stream:
        deployments = [
            doc
            for doc in yaml.safe_load_all(stream)
            if doc
            and doc["kind"] == "Deployment"
            and doc["metadata"]["name"] == "mcp-korebridge"
        ]
    (deployment,) = deployments
    containers = deployment["spec"]["template"]["spec"]["containers"]
    (bridge,) = [c for c in containers if c["name"] == "mcp-korebridge"]
    (url,) = [
        row["value"] for row in bridge["env"] if row["name"] == "KOREBRIDGE_API_URL"
    ]
    assert tools["baseEnv"] == service["baseEnv"] == "KOREBRIDGE_API_URL"
    assert url == tools["baseDefault"] == service["baseDefault"]
    patch = ROOT / "deploy/k8s/patches/korenet-api-bridge-env.yaml"
    api = yaml.safe_load(patch.read_text(encoding="utf-8"))
    env = api["spec"]["template"]["spec"]["containers"][0]["env"]
    assert url in {row.get("value") for row in env}
    values = ROOT / "Infrastructure/helm/korenet-umbrella/charts/korebridge/values.yaml"
    chart = yaml.safe_load(values.read_text(encoding="utf-8"))
    assert urlsplit(url).port == chart["service"]["port"]
