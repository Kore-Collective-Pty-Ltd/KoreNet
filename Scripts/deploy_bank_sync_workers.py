"""Roll out ledger-events subscriptions + ledger-sync workers for every
bank agent missing one, plus agent-nodes for rail subs lacking agents.

Idempotent: subscription create is upsert-safe; kubectl apply is a no-op
when the spec is unchanged. Non-financial — workers have no posting
authority (READ_LEDGER/RECONCILE/PUBLISH_LEDGER_EVENT only).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

NS = "korenet"
SB_NS = "korenet-servicebus-premium"
SB_RG = "korenetprod"
IMAGE = "korenetsacr.azurecr.io/bank-ledger-sync:77.7.9-25c2aba5c5"
AGENT_IMAGE = "korenetsacr.azurecr.io/bank-agent-node:1.1.6-58a422cf5f"
AGENTS_WITHOUT_WORKER_OK = {"fnb"}  # fnb worker exists already; kept for clarity

# bank slugs that already have a worker under an omegafinal-vocab name
WORKER_ALIASES = {
    "jpmorgan": "jpm",
    "standardbank": "sbsa",
    "capitec": "capitec",
    "absa": "absa",
    "bidvest": "bidvest",
    "cbza": "cbza",
    "discovery": "discovery",
    "investec": "investec",
    "nedbank": "nedbank",
    "rmb": "rmb",
    "fnb": "fnb",
}
EXISTING_WORKER_SLUGS = set(WORKER_ALIASES.values())

# banks with rail-events subs but no edge/agent — standalone identity
EXTRA_BANKS = {
    "postbank": {
        "key": "POSTBANK",
        "name": "Postbank",
        "bic": "",
        "region": "south_africa",
    },
    "standardchartered": {
        "key": "STANDARD_CHARTERED",
        "name": "Standard Chartered",
        "bic": "SCBLZAJJ",
        "region": "emea",
    },
}


def sh(*args, check=True, inp=None):
    r = subprocess.run(list(args), input=inp, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"{args[0]} failed: {r.stderr[:400]}")
    return r


def ensure_ledger_sub(slug: str) -> None:
    sh(
        "az.cmd",
        "servicebus",
        "topic",
        "subscription",
        "create",
        "--namespace-name",
        SB_NS,
        "-g",
        SB_RG,
        "--topic-name",
        "ledger-events",
        "--name",
        f"{slug}-ledger-sync",
        "--max-delivery-count",
        "10",
        "--lock-duration",
        "PT1M",
        check=False,
    )


def worker_manifest(slug: str, meta: dict) -> dict:
    name = f"{slug}-ledger-sync-worker"
    labels = {
        "app": name,
        "bank": slug,
        "component": "ledger-sync-worker",
        "layer": "integrations",
        "version": "1.0.0",
    }
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"name": name, "namespace": NS, "labels": labels},
        "spec": {
            "replicas": 1,
            "strategy": {"type": "Recreate"},
            "selector": {"matchLabels": {"app": name}},
            "template": {
                "metadata": {
                    "labels": {**labels, "azure.workload.identity/use": "true"}
                },
                "spec": {
                    "serviceAccountName": "bank-ledger-sync",
                    "securityContext": {
                        "runAsNonRoot": True,
                        "runAsUser": 1000,
                        "fsGroup": 1000,
                        "seccompProfile": {"type": "RuntimeDefault"},
                    },
                    "volumes": [
                        {
                            "name": "tmp",
                            "emptyDir": {"medium": "Memory", "sizeLimit": "16Mi"},
                        }
                    ],
                    "containers": [
                        {
                            "name": name,
                            "image": IMAGE,
                            "imagePullPolicy": "IfNotPresent",
                            "command": ["python", "sync_worker.py"],
                            "readinessProbe": {
                                "exec": {
                                    "command": [
                                        "python",
                                        "sync_worker.py",
                                        "--check-ready",
                                    ]
                                },
                                "periodSeconds": 10,
                                "timeoutSeconds": 5,
                                "failureThreshold": 1,
                            },
                            "envFrom": [
                                {"configMapRef": {"name": "bank-ledger-sync-config"}}
                            ],
                            "env": [
                                {"name": "KORENET_BANK_ID", "value": meta["key"]},
                                {"name": "KORENET_BANK_NAME", "value": meta["name"]},
                                {
                                    "name": "KORENET_BANK_BIC",
                                    "value": meta.get("bic", ""),
                                },
                                {
                                    "name": "FNB_SERVICE_BUS_SUBSCRIPTION",
                                    "value": f"{slug}-ledger-sync",
                                },
                                {
                                    "name": "KORENET_BANK_SUBSCRIPTION",
                                    "value": f"{slug}-ledger-sync",
                                },
                                {"name": "TMPDIR", "value": "/tmp"},
                                {
                                    "name": "POD_NAMESPACE",
                                    "valueFrom": {
                                        "fieldRef": {"fieldPath": "metadata.namespace"}
                                    },
                                },
                                {
                                    "name": "SERVICE_BUS_NAMESPACE_FQDN",
                                    "valueFrom": {
                                        "configMapKeyRef": {
                                            "name": "korenet-eventbus",
                                            "key": "namespaceFqdn",
                                            "optional": True,
                                        }
                                    },
                                },
                                {
                                    "name": "KORENET_SQL_CONNECTION_STRING",
                                    "valueFrom": {
                                        "secretKeyRef": {
                                            "name": "bank-ledger-sync-secrets",
                                            "key": "pgConnectionString",
                                            "optional": True,
                                        }
                                    },
                                },
                                {
                                    "name": "ICI_WEBHOOK_SECRET",
                                    "valueFrom": {
                                        "secretKeyRef": {
                                            "name": "bank-ledger-sync-secrets",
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
                            ],
                            "volumeMounts": [{"name": "tmp", "mountPath": "/tmp"}],
                            "securityContext": {
                                "allowPrivilegeEscalation": False,
                                "readOnlyRootFilesystem": True,
                                "capabilities": {"drop": ["ALL"]},
                            },
                            "resources": {
                                "requests": {"cpu": "50m", "memory": "160Mi"},
                                "limits": {"cpu": "500m", "memory": "512Mi"},
                            },
                        }
                    ],
                },
            },
        },
    }


def agent_manifest(slug: str, meta: dict) -> dict:
    name = f"{slug}-agent-node"
    labels = {"app": name, "bank": slug, "layer": "integrations"}
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"name": name, "namespace": NS, "labels": labels},
        "spec": {
            "replicas": 1,
            "selector": {"matchLabels": {"app": name}},
            "template": {
                "metadata": {"labels": labels},
                "spec": {
                    "containers": [
                        {
                            "name": name,
                            "image": AGENT_IMAGE,
                            "ports": [{"containerPort": 8080}],
                            "env": [
                                {
                                    "name": "KORENET_EDGE_NODE_ID",
                                    "value": f"agent-{slug}",
                                },
                                {
                                    "name": "KORENET_EDGE_REGION",
                                    "value": meta["region"],
                                },
                                {"name": "KORENET_BANK_SLUG", "value": slug},
                                {"name": "KORENET_BANK_KEY", "value": meta["key"]},
                                {
                                    "name": "KORENET_BANK_BIC",
                                    "value": meta.get("bic", ""),
                                },
                                {"name": "KORENET_BANK_NAME", "value": meta["name"]},
                                {
                                    "name": "ICI_WEBHOOK_URL",
                                    "value": "http://inward-confirmation-ingestor.default.svc.cluster.local",
                                },
                                {
                                    "name": "UNIVERSAL_SETTLEMENT_URL",
                                    "value": "http://universal-settlement.korenet.svc.cluster.local",
                                },
                                {
                                    "name": "BANK_SERVICE_BUS_TOPIC",
                                    "value": "rail-events",
                                },
                                {
                                    "name": "BANK_SERVICE_BUS_SUBSCRIPTION",
                                    "value": f"{slug}-ledger-sync",
                                },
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
                            ],
                        }
                    ],
                },
            },
        },
    }


def main() -> None:
    meta = json.load(open(os.environ["BANK_META"]))
    targets = {
        s: m
        for s, m in meta.items()
        if s not in WORKER_ALIASES and s not in EXISTING_WORKER_SLUGS
    }
    targets.update(EXTRA_BANKS)
    print(f"deploying workers+subs for {len(targets)} banks")

    for slug, m in sorted(targets.items()):
        ensure_ledger_sub(slug)
        dep = worker_manifest(slug, m)
        sh("kubectl", "apply", "-f", "-", inp=json.dumps(dep))
        print("worker:", slug)

    for slug, m in EXTRA_BANKS.items():
        dep = agent_manifest(slug, m)
        sh("kubectl", "apply", "-f", "-", inp=json.dumps(dep))
        print("agent:", slug)


if __name__ == "__main__":
    sys.exit(main())
