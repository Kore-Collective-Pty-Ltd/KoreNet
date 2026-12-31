"""Offline renderer for the two existing observer deployments. Never applies changes.

Supply a reviewed, non-secret JSON file with payments_image and gateway_image
(immutable ACR references), payments_client_id, api_scope, payments_url and
api_url. Both HTTPS hosts must be approved for the workload and accessible via
its existing TLS trust. Keep the current Entra tenant, gateway client, replica
counts, service accounts, disruption budgets and pod selectors.

Stage after the read API is verified. Check the workload federation, TLS
including any required mesh client authentication, permissions and rollback
digests independently. Rendering does not authorize or certify a release.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from uuid import UUID

import yaml

ROOT = Path(__file__).resolve().parents[1] / "deploy" / "k8s"
PAYMENTS = "mcp-payments"
GATEWAY = "mcp-sovereign-gateway"
NAMESPACE = "korenet-copilot"


def deployment(name):
    path = ROOT / name / "deployment.yaml"
    with path.open(encoding="utf-8") as source:
        (doc,) = [obj for obj in yaml.safe_load_all(source)
                  if obj and obj.get("kind") == "Deployment"]
    spec = doc["spec"]
    if (doc["metadata"]["name"] != name or doc["metadata"]["namespace"] != NAMESPACE
            or spec["replicas"] != int(doc["metadata"]["annotations"]["korenet.io/approved-replicas"])
            or spec["replicas"] < 2
            or spec["selector"]["matchLabels"]["app"] != name
            or spec["template"]["metadata"]["labels"]["app"] != name
            or spec["template"]["metadata"]["labels"]["azure.workload.identity/use"] != "true"):
        raise ValueError("Unexpected workload selection, identity or scale")
    (container,) = [c for c in spec["template"]["spec"]["containers"] if c["name"] == name]
    spec["strategy"] = {"type": "RollingUpdate", "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1}}
    return doc, container


def render(config):
    if set(config) != {"payments_client_id", "api_scope", "payments_url", "api_url",
                      "payments_image", "gateway_image"}:
        raise ValueError("Supply only the six non-secret release parameters")
    payments, observer = deployment(PAYMENTS)
    gateway, hub = deployment(GATEWAY)
    for container, repo, key in ((observer, "payments", "payments_image"),
                                 (hub, "sovereign-gateway", "gateway_image")):
        if not re.fullmatch(r"korenetsacr\.azurecr\.io/mcp/" + repo + r"@sha256:[0-9a-f]{64}", config[key]):
            raise ValueError("Expected an immutable image for " + repo)
        container["image"] = config[key]
    host = r"https://[a-z0-9][-a-z0-9.]*\.(?:korenet\.cloud|korenet-copilot\.svc\.cluster\.local|korenet\.svc\.cluster\.local)(?::[0-9]{1,5})?"
    if (not re.fullmatch(host + "/mcp", config["payments_url"])
            or not re.fullmatch(host, config["api_url"])
            or config["payments_url"] == config["api_url"] + "/mcp"):
        raise ValueError("Expected distinct approved HTTPS endpoints")
    # The previous Helm destination continued to receive direct traffic
    # outside ingress. Never reintroduce it via a release override.
    if any(url.split("/")[2].split(".")[0] == "korenet-akskoreneet-korenet-api"
           for url in (config["api_url"], config["payments_url"])):
        raise ValueError("Retired Payments API destination")
    existing = {item["name"]: item.get("value") for item in hub["env"]}
    client = str(UUID(config["payments_client_id"]))
    gateway_client = str(UUID(existing["ENTRA_CLIENT_ID"]))
    tenant = str(UUID(existing["ENTRA_TENANT_ID"]))
    scope = config["api_scope"]
    if (not UUID(client).int or client == gateway_client
            or not re.fullmatch(r"api://[a-zA-Z0-9.-]+/transfers\.read", scope)
            or scope.split("/")[2].lower() in {client, gateway_client}):
        raise ValueError("Require distinct delegated read audiences")

    def bind(container, values, remove=()):
        container["env"] = [item for item in container["env"]
                            if item["name"] not in values and item["name"] not in remove]
        container["env"].extend({"name": k, "value": v} for k, v in values.items())

    bind(observer, {
        "MCP_HTTP_ENABLED": "true", "KORENET_API_BASE_URL": config["api_url"],
        "KORENET_API_INTERNAL_URL": config["api_url"], "KORENET_USE_CLUSTER_INTERNAL": "false",
        "ENTRA_TENANT_ID": tenant, "PAYMENTS_GATEWAY_CLIENT_ID": gateway_client,
        "PAYMENTS_MCP_CLIENT_ID": client, "PAYMENTS_API_READ_SCOPE": scope,
    }, remove=("KORENET_API_BEARER", "KORENET_JWT_SECRET"))
    bind(hub, {"FLEET_MCP_PAYMENTS_URL": config["payments_url"], "PAYMENTS_MCP_CLIENT_ID": client})
    return payments, gateway


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    opts = parser.parse_args()
    manifests = render(json.loads(opts.config.read_text(encoding="utf-8")))
    yaml.safe_dump_all(manifests, sys.stdout, sort_keys=False)
