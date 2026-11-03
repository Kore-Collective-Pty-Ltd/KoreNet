"""Roll out the real edge-gateway image over the nginx edge stubs.

For every ``edge-*`` deployment in the ``korenet`` namespace:
- swaps ``nginx:1.27-alpine`` for the edge-gateway image
- removes the nginx configMap volume/mount (the app serves its own routes)
- keeps the upstream CA secret mount; points the app at it
- sets the readiness probe to /readyz (upstream-down => NotReady; missing bank
  credentials => degraded-but-serving, per the fnb-edge doctrine)
- adds EDGE env: ingestor URL, CA bundle path. Bank SFTP credentials are NOT
  set here — each bank activates collection when its Key Vault-backed env
  lands (``<BANK_KEY>_COLLECTION_ENABLED=true`` + ``<BANK_KEY>_SFTP_*``).

Usage: python Scripts/edge_gateway_rollout.py [--image IMAGE] [--dry-run]
"""

import json
import subprocess
import sys

NAMESPACE = "korenet"
IMAGE = "korenetsacr.azurecr.io/edge-gateway:1.1.1-cff79de095"
ICI_URL = "http://inward-confirmation-ingestor.default.svc.cluster.local"


def sh(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["kubectl", *args], capture_output=True, text=True, check=check
    )


def main() -> None:
    dry = "--dry-run" in sys.argv
    image = IMAGE
    for i, a in enumerate(sys.argv):
        if a == "--image" and i + 1 < len(sys.argv):
            image = sys.argv[i + 1]

    deps = json.loads(
        sh("get", "deploy", "-n", NAMESPACE, "-o", "json").stdout
    )["items"]
    edges = [d for d in deps if d["metadata"]["name"].startswith("edge-")]
    print(f"{len(edges)} edge deployments found")

    for dep in edges:
        name = dep["metadata"]["name"]
        spec = dep["spec"]["template"]["spec"]
        c = spec["containers"][0]

        # nginx pod => real gateway pod
        patch = {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": c["name"],
                                "image": image,
                                "env": [
                                    *[
                                        e
                                        for e in c.get("env", [])
                                        if e.get("name")
                                        != "KORENET_EDGE_UPSTREAM_CA_BUNDLE"
                                    ],
                                    {"name": "ICI_WEBHOOK_URL", "value": ICI_URL},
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
                                        "name": "EDGE_INSTRUCTION_BUS_URL",
                                        "valueFrom": {
                                            "secretKeyRef": {
                                                "name": "edge-gateway-secrets",
                                                "key": "serviceBusConnection",
                                                "optional": True,
                                            }
                                        },
                                    },
                                    {
                                        "name": "UNIVERSAL_SETTLEMENT_URL",
                                        "value": "http://universal-settlement.korenet.svc.cluster.local",
                                    },
                                ],
                                "readinessProbe": {
                                    "httpGet": {"path": "/readyz", "port": "http"},
                                    "initialDelaySeconds": 5,
                                    "periodSeconds": 10,
                                    "timeoutSeconds": 5,
                                },
                                "livenessProbe": {
                                    "httpGet": {"path": "/health", "port": "http"},
                                    "initialDelaySeconds": 10,
                                    "periodSeconds": 30,
                                    "timeoutSeconds": 5,
                                    "failureThreshold": 5,
                                },
                                "volumeMounts": [
                                    vm
                                    for vm in c.get("volumeMounts", [])
                                    if vm["name"] != "nginx-config"
                                ],
                            }
                        ],
                        "volumes": [
                            v
                            for v in spec.get("volumes", [])
                            if v["name"] != "nginx-config"
                        ],
                    }
                }
            }
        }
        if dry:
            print(f"[dry-run] would patch {name} -> {image}")
            continue
        r = sh(
            "patch", "deployment", name, "-n", NAMESPACE,
            "--type", "strategic",
            "-p", json.dumps(patch),
            check=False,
        )
        if r.returncode == 0:
            print(f"patched {name}")
        else:
            print(f"FAILED {name}: {r.stderr.strip()}")

    if not dry:
        print("\nWatch rollout: kubectl get pods -n", NAMESPACE, "-l app=regional-edge -w")


if __name__ == "__main__":
    main()
