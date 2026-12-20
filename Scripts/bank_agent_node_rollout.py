"""Roll out a bank-agent-node per bank, mirroring the fnb-agent-node pattern.

Reads each existing ``edge-*`` deployment for the bank's identity env
(slug/key/bic/region), then creates ``<slug>-agent-node`` Deployment + Service
in the ``korenet`` namespace:

- no bank credentials required — instructions arrive via Service Bus
  subscription (``EDGE_INSTRUCTION_BUS_URL`` -> rail-events /
  ``<slug>-ledger-sync``) or HTTP push from universal-settlement
- evidence forwarding to the inward-confirmation-ingestor signed with
  ICI_WEBHOOK_SECRET from the shared ``edge-gateway-secrets``

Usage: python Scripts/bank_agent_node_rollout.py [--image IMAGE] [--dry-run]
"""

import json
import subprocess
import sys

NAMESPACE = "korenet"
IMAGE = "korenetsacr.azurecr.io/bank-agent-node:1.4.0-forward-resilience"
ICI_URL = "http://inward-confirmation-ingestor.default.svc.cluster.local"
US_URL = "http://universal-settlement.korenet.svc.cluster.local:8080"

# Banks whose ``{slug}-agent-node`` name is already occupied by a different
# deployment (e.g. fnb-agent-node is a bespoke HTTP-intake/publish service,
# not the generic pull consumer). The override deploys the generic agent
# under an alternate name so a rollout never clobbers the incumbent.
NAME_OVERRIDES = {"fnb": "fnb-bank-agent-node"}


def sh(*args: str, input: str = None, check: bool = True):
    return subprocess.run(
        ["kubectl", *args], input=input, capture_output=True, text=True, check=check
    )


def bank_env(c):
    return {e["name"]: e.get("value", "") for e in c.get("env", [])}


def manifests(bank, image):
    slug, key = bank["slug"], bank["key"]
    name = NAME_OVERRIDES.get(slug, f"{slug}-agent-node")
    env = [
        {"name": "KORENET_EDGE_NODE_ID", "value": f"agent-{slug}"},
        {"name": "KORENET_EDGE_REGION", "value": bank["region"]},
        {"name": "KORENET_BANK_SLUG", "value": slug},
        {"name": "KORENET_BANK_KEY", "value": key},
        {"name": "KORENET_BANK_BIC", "value": bank["bic"]},
        {"name": "KORENET_BANK_NAME", "value": bank["name"]},
        {"name": "ICI_WEBHOOK_URL", "value": ICI_URL},
        {"name": "UNIVERSAL_SETTLEMENT_URL", "value": US_URL},
        {"name": "BANK_SERVICE_BUS_TOPIC", "value": "rail-events"},
        {"name": "BANK_SERVICE_BUS_SUBSCRIPTION", "value": f"{slug}-ledger-sync"},
        {
            "name": "ICI_WEBHOOK_SECRET",
            "valueFrom": {
                "secretKeyRef": {
                    "name": "edge-gateway-secrets",
                    "key": "iciWebhookSecret",
                    "optional": True,
                }
            },
        },
        {
            "name": "RTN_CALLBACK_TOKEN",
            "valueFrom": {
                "secretKeyRef": {
                    "name": "bank-ledger-sync-secrets",
                    "key": "rtnCallbackToken",
                    "optional": True,
                }
            },
        },
        {
            "name": "EDGE_INSTRUCTION_BUS_URL",
            "valueFrom": {
                "secretKeyRef": {
                    "name": "edge-gateway-secrets",
                    "key": "serviceBusConnection",
                    "optional": True,
                }
            },
        },
        # Estate convention: SQL Server is the system-of-record provider.
        {"name": "KORE_DB_PROVIDER", "value": "sqlserver"},
        {"name": "FABRIC_DB_PROVIDER", "value": "sqlserver"},
        {
            "name": "CONNECTIONSTRINGS__FABRICSQLDB",
            "valueFrom": {
                "secretKeyRef": {
                    "name": "korenet-sql-connection",
                    "key": "ConnectionStrings__FabricSqlDb",
                    "optional": True,
                }
            },
        },
        {
            "name": "KORENET_SQL_CONNECTION_STRING",
            "valueFrom": {
                "secretKeyRef": {
                    "name": "korenet-sql-connection",
                    "key": "KORENET_SQL_CONNECTION_STRING",
                    "optional": True,
                }
            },
        },
    ]
    labels = {"app": "bank-agent-node", "bank": slug, "region": bank["region"]}
    deploy = {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"name": name, "namespace": NAMESPACE, "labels": labels},
        "spec": {
            "replicas": 1,
            "selector": {"matchLabels": labels},
            "template": {
                "metadata": {"labels": labels},
                "spec": {
                    "containers": [
                        {
                            "name": "bank-agent-node",
                            "image": image,
                            "imagePullPolicy": "IfNotPresent",
                            "env": env,
                            "ports": [{"containerPort": 8080, "name": "http"}],
                            "livenessProbe": {
                                "httpGet": {"path": "/health", "port": "http"},
                                "initialDelaySeconds": 5,
                                "periodSeconds": 30,
                                "timeoutSeconds": 5,
                                "failureThreshold": 5,
                            },
                            "readinessProbe": {
                                "httpGet": {"path": "/readyz", "port": "http"},
                                "initialDelaySeconds": 5,
                                "periodSeconds": 10,
                                "timeoutSeconds": 5,
                            },
                            "resources": {
                                "limits": {"cpu": "500m", "memory": "512Mi"},
                                "requests": {"cpu": "100m", "memory": "192Mi"},
                            },
                        }
                    ]
                },
            },
        },
    }
    svc = {
        "apiVersion": "v1",
        "kind": "Service",
        "metadata": {"name": name, "namespace": NAMESPACE, "labels": labels},
        "spec": {
            "selector": labels,
            "ports": [{"name": "http", "port": 8080, "targetPort": "http"}],
        },
    }
    return deploy, svc


def main():
    dry = "--dry-run" in sys.argv
    image = IMAGE
    for i, a in enumerate(sys.argv):
        if a == "--image" and i + 1 < len(sys.argv):
            image = sys.argv[i + 1]

    deps = json.loads(sh("get", "deploy", "-n", NAMESPACE, "-o", "json").stdout)[
        "items"
    ]
    edges = [d for d in deps if d["metadata"]["name"].startswith("edge-")]
    existing = {d["metadata"]["name"]: d["metadata"].get("labels", {}) for d in deps}
    print(f"{len(edges)} edge deployments -> bank-agent-nodes")

    for dep in edges:
        c = dep["spec"]["template"]["spec"]["containers"][0]
        env = bank_env(c)
        bank = {
            "slug": env.get("KORENET_BANK_SLUG", ""),
            "key": env.get("KORENET_BANK_KEY", ""),
            "bic": env.get("KORENET_BANK_BIC", ""),
            "name": env.get("KORENET_BANK_NAME", env.get("KORENET_BANK_SLUG", "")),
            "region": env.get("KORENET_EDGE_REGION", "unknown"),
        }
        if not bank["slug"]:
            print(f"skip {dep['metadata']['name']} — no bank slug")
            continue
        target = NAME_OVERRIDES.get(bank["slug"], f"{bank['slug']}-agent-node")
        incumbent = existing.get(target)
        if incumbent is not None and incumbent.get("app") != "bank-agent-node":
            print(
                f"skip {bank['slug']} — {target} exists and is not a "
                "bank-agent-node (add a NAME_OVERRIDES entry)"
            )
            continue
        for obj in manifests(bank, image):
            if dry:
                print(f"[dry-run] {obj['kind']} {obj['metadata']['name']}")
                continue
            r = sh("apply", "-f", "-", input=json.dumps(obj), check=False)
            print(
                f"{obj['kind']} {obj['metadata']['name']}:",
                r.stdout.strip() or r.stderr.strip(),
            )


if __name__ == "__main__":
    main()
