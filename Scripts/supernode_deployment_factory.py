#!/usr/bin/env python3
"""Universal SuperNode Deployment Factory: desired-state manifest renderer.

OMEGA777 Workstream C, Part III / XVII 17.2. Renders the Kubernetes manifest
set for one registry node from its factory class and the federation topology:
ServiceAccount (Entra workload identity), Deployment (digest-pinned image,
health probes, resource limits, anti-affinity, zone spread), Service,
HorizontalPodAutoscaler, PodDisruptionBudget and a default-deny NetworkPolicy
whose allowed peers are the node's topology edges.

The factory renders only. It never calls kubectl, helm or Azure; applying
the output is a human / Azure DevOps pipeline step. It refuses (exit 2):
  * EXTERNAL_OPERATOR nodes - KoreNet does not deploy external agents;
  * nodes whose lifecycle has not passed DISCOVERY and CLASSIFICATION;
  * BANK_RESIDENT nodes before INSTITUTIONAL_AUTHORIZATION is evidenced;
  * images that are not <registry>/<repo>@sha256:<digest>;
  * a workload identity client id that is not a UUID;
  * retired nodes, and any input set that fails validation.
The caller supplies the image's numeric non-root UID and its real health
path(s); the factory does not guess them.

  python Scripts/supernode_deployment_factory.py --plan
  python Scripts/supernode_deployment_factory.py --node SN-CORE-KOREID \\
      --image korenetsacr.azurecr.io/korenet/koreid@sha256:<64 hex> \\
      --client-id <entra app client id> --correlation-id <id> \\
      --run-as-user <uid> --live-path <path> [--ready-path <path>] --out build/sn
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "supernode_infrastructure", ROOT / "Scripts" / "supernode_infrastructure.py"
)
infra = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(infra)

REGISTRY_HOST = "korenetsacr.azurecr.io"
IMAGE_RE = re.compile(
    r"^"
    + re.escape(REGISTRY_HOST)
    + r"/[a-z0-9]+(?:[._/-][a-z0-9]+)*@sha256:[0-9a-f]{64}$"
)
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
HEALTH_PATH_RE = re.compile(r"^/[A-Za-z0-9._~/-]*$")
CORRELATION_RE = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
LABEL_ID = "korenet.cloud/supernode-id"
LABEL_CLASS = "korenet.cloud/supernode-class"
FACTORY_VERSION_KEY = "korenet.cloud/factory-version"
PRIVATE_RANGES = ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]


class Refused(Exception):
    """The factory will not render this node."""


def k8s_name(node_id: str) -> str:
    return node_id.lower().replace("_", "-")[:63].rstrip("-")


def _stage(lc: dict, stage_id: str) -> str:
    return next(s["result"] for s in lc["onboarding"] if s["stage"] == stage_id)


def eligibility(node: dict, factory: dict, placement: dict) -> tuple[bool, str]:
    if node.get("hosting") == "EXTERNAL_OPERATOR":
        return False, "EXTERNAL_OPERATOR: deployed and owned by the external operator"
    lc = infra.lifecycle(node, factory, placement)
    if lc["currentStage"] == "CONTROLLED_RETIREMENT":
        return False, "node is retired (CONTROLLED_RETIREMENT recorded)"
    for stage in ("DISCOVERY", "CLASSIFICATION"):
        if _stage(lc, stage) != infra.PASS:
            return False, f"lifecycle {stage} not passed"
    cls = infra.resolve_class(node, factory)
    required = cls.get("requiresStage")
    if required and _stage(lc, required) != infra.PASS:
        return False, f"class {cls['id']} requires {required} evidence first"
    return True, f"class {cls['id']}; lifecycle at {lc['currentStage']}"


def plan(registry: dict, factory: dict, placement: dict) -> list[dict]:
    errors = infra.validate(registry, factory, placement)
    if errors:
        raise Refused("; ".join(errors))
    nodes = {n["id"]: n for n in registry["nodes"]}
    order = infra.dependency_order(registry, factory)
    rest = sorted(set(nodes) - set(order))
    out = []
    for nid in order + rest:
        ok, why = eligibility(nodes[nid], factory, placement)
        out.append({"node": nid, "renderable": ok, "reason": why})
    return out


def _peers(node_id: str, topo: dict) -> list[str]:
    peers = set()
    for e in topo["edges"]:
        if e["from"] == node_id:
            peers.add(e["to"])
        elif e["to"] == node_id:
            peers.add(e["from"])
    return sorted(peers)


def _ns(name: str) -> dict:
    return {"matchLabels": {"kubernetes.io/metadata.name": name}}


def _peer_namespace(peer: str, placement: dict, namespace: str) -> str:
    """A peer's namespace from cluster placement; else the render namespace."""
    for p in placement.get("placements") or []:
        if p["node"] == peer and p.get("namespace"):
            return p["namespace"]
    return namespace


def _peer_selector(peer: str, factory: dict, placement: dict, namespace: str) -> dict:
    for cp in factory["topology"].get("controlPoints") or []:
        if cp["id"] == peer:
            return {
                "namespaceSelector": _ns(cp["namespace"]),
                "podSelector": {"matchLabels": cp["podSelector"]},
            }
    return {
        "namespaceSelector": _ns(_peer_namespace(peer, placement, namespace)),
        "podSelector": {"matchLabels": {LABEL_ID: k8s_name(peer)}},
    }


def render_node(
    node_id: str,
    image: str,
    client_id: str,
    correlation_id: str,
    namespace: str,
    registry: dict,
    factory: dict,
    placement: dict,
    run_as_user: int,
    live_path: str,
    ready_path: str | None = None,
    port: int = 8080,
) -> tuple[list[dict], dict]:
    errors = infra.validate(registry, factory, placement)
    if errors:
        raise Refused("; ".join(errors))
    node = next((n for n in registry["nodes"] if n["id"] == node_id), None)
    if node is None:
        raise Refused(f"unknown node {node_id!r}")
    ok, why = eligibility(node, factory, placement)
    if not ok:
        raise Refused(why)
    if not IMAGE_RE.match(image):
        raise Refused(
            f"image must be {REGISTRY_HOST}/<repo>@sha256:<64 hex>; got {image!r}"
        )
    if not UUID_RE.match(client_id):
        raise Refused("client id must be a lowercase UUID")
    if not CORRELATION_RE.match(correlation_id):
        raise Refused("correlation id must match [A-Za-z0-9._:-]{8,128}")
    if (
        not isinstance(run_as_user, int)
        or isinstance(run_as_user, bool)
        or run_as_user < 1
    ):
        raise Refused("run-as-user must be the image's numeric non-root UID")
    ready_path = ready_path or live_path
    for path in (live_path, ready_path):
        if not HEALTH_PATH_RE.match(path or ""):
            raise Refused(f"health path must be an absolute URL path; got {path!r}")

    cls = infra.resolve_class(node, factory)
    prof = factory["profiles"][cls["profile"]]
    name = k8s_name(node_id)
    labels = {
        "app.kubernetes.io/name": name,
        "app.kubernetes.io/part-of": "korenet-supernodes",
        "app.kubernetes.io/managed-by": "supernode-deployment-factory",
        LABEL_ID: name,
        LABEL_CLASS: cls["id"],
    }
    annotations = {
        FACTORY_VERSION_KEY: factory["version"],
        "korenet.cloud/correlation-id": correlation_id,
        "korenet.cloud/hosting": node["hosting"],
    }
    meta = {
        "name": name,
        "namespace": namespace,
        "labels": labels,
        "annotations": annotations,
    }
    selector = {"matchLabels": {LABEL_ID: name}}
    probe = lambda path, delay: {  # noqa: E731
        "httpGet": {"path": path, "port": "http"},
        "initialDelaySeconds": delay,
        "periodSeconds": 10,
        "failureThreshold": 3,
    }
    pod_labels = {**labels, "azure.workload.identity/use": "true"}
    deployment = {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": meta,
        "spec": {
            "replicas": prof["replicas"],
            "revisionHistoryLimit": 5,
            "selector": selector,
            "strategy": {
                "type": "RollingUpdate",
                "rollingUpdate": {"maxSurge": 1, "maxUnavailable": 0},
            },
            "template": {
                "metadata": {"labels": pod_labels, "annotations": annotations},
                "spec": {
                    "serviceAccountName": name,
                    "automountServiceAccountToken": True,
                    "securityContext": {
                        "runAsNonRoot": True,
                        "runAsUser": run_as_user,
                        "runAsGroup": run_as_user,
                        "seccompProfile": {"type": "RuntimeDefault"},
                    },
                    "affinity": {
                        "podAntiAffinity": {
                            "preferredDuringSchedulingIgnoredDuringExecution": [
                                {
                                    "weight": 100,
                                    "podAffinityTerm": {
                                        "labelSelector": selector,
                                        "topologyKey": "kubernetes.io/hostname",
                                    },
                                }
                            ]
                        }
                    },
                    "topologySpreadConstraints": [
                        {
                            "maxSkew": 1,
                            "topologyKey": "topology.kubernetes.io/zone",
                            "whenUnsatisfiable": "ScheduleAnyway",
                            "labelSelector": selector,
                        }
                    ],
                    "containers": [
                        {
                            "name": name,
                            "image": image,
                            "imagePullPolicy": "IfNotPresent",
                            "ports": [{"name": "http", "containerPort": port}],
                            "env": [
                                {"name": "SUPERNODE_ID", "value": node_id},
                                {"name": "SUPERNODE_CLASS", "value": cls["id"]},
                                {"name": "SUPERNODE_MODE", "value": "FAIL_CLOSED"},
                            ],
                            "resources": {
                                "requests": prof["requests"],
                                "limits": prof["limits"],
                            },
                            "startupProbe": probe(live_path, 0)
                            | {"failureThreshold": 30},
                            "livenessProbe": probe(live_path, 10),
                            "readinessProbe": probe(ready_path, 5),
                            "securityContext": {
                                "allowPrivilegeEscalation": False,
                                "readOnlyRootFilesystem": True,
                                "capabilities": {"drop": ["ALL"]},
                            },
                        }
                    ],
                },
            },
        },
    }
    topo = infra.topology(registry, factory)
    peers = [
        _peer_selector(p, factory, placement, namespace) for p in _peers(node_id, topo)
    ]
    netpol = {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "NetworkPolicy",
        "metadata": meta,
        "spec": {
            "podSelector": selector,
            "policyTypes": ["Ingress", "Egress"],
            "ingress": (
                [{"from": peers, "ports": [{"protocol": "TCP", "port": port}]}]
                if peers
                else []
            ),
            "egress": [
                {
                    "to": [{"namespaceSelector": {}}],
                    "ports": [
                        {"protocol": "UDP", "port": 53},
                        {"protocol": "TCP", "port": 53},
                    ],
                },
                *([{"to": peers}] if peers else []),
                {
                    "to": [
                        {"ipBlock": {"cidr": "0.0.0.0/0", "except": PRIVATE_RANGES}}
                    ],
                    "ports": [{"protocol": "TCP", "port": 443}],
                },
            ],
        },
    }
    manifests = [
        {
            "apiVersion": "v1",
            "kind": "ServiceAccount",
            "metadata": {
                **meta,
                "annotations": {
                    **annotations,
                    "azure.workload.identity/client-id": client_id,
                },
            },
        },
        deployment,
        {
            "apiVersion": "v1",
            "kind": "Service",
            "metadata": meta,
            "spec": {
                "type": "ClusterIP",
                "selector": selector["matchLabels"],
                "ports": [{"name": "http", "port": 80, "targetPort": "http"}],
            },
        },
        {
            "apiVersion": "autoscaling/v2",
            "kind": "HorizontalPodAutoscaler",
            "metadata": meta,
            "spec": {
                "scaleTargetRef": {
                    "apiVersion": "apps/v1",
                    "kind": "Deployment",
                    "name": name,
                },
                "minReplicas": prof["replicas"],
                "maxReplicas": prof["maxReplicas"],
                "metrics": [
                    {
                        "type": "Resource",
                        "resource": {
                            "name": "cpu",
                            "target": {"type": "Utilization", "averageUtilization": 70},
                        },
                    }
                ],
            },
        },
        {
            "apiVersion": "policy/v1",
            "kind": "PodDisruptionBudget",
            "metadata": meta,
            "spec": {"minAvailable": prof["pdbMinAvailable"], "selector": selector},
        },
        netpol,
    ]
    text = yaml.safe_dump_all(manifests, sort_keys=False)
    lc = infra.lifecycle(node, factory, placement)
    record = {
        "schema": "korenet.supernode-factory-record/v1",
        "factoryVersion": factory["version"],
        "node": node_id,
        "class": cls["id"],
        "namespace": namespace,
        "image": image,
        "correlationId": correlation_id,
        "manifestSha256": hashlib.sha256(text.encode()).hexdigest(),
        "lifecycleStage": lc["currentStage"],
        "nextStage": lc["nextStage"],
        "networkPeers": _peers(node_id, topo),
        "applied": False,
        "note": "Rendered desired state only. Not applied; not evidence of provisioning.",
    }
    return manifests, record


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--plan", action="store_true", help="print the deployment plan")
    ap.add_argument("--node")
    ap.add_argument("--image")
    ap.add_argument("--client-id")
    ap.add_argument("--correlation-id")
    ap.add_argument("--namespace", default="korenet")
    ap.add_argument("--run-as-user", type=int, help="image's numeric non-root UID")
    ap.add_argument("--live-path", help="liveness/startup HTTP path the image serves")
    ap.add_argument("--ready-path", help="readiness HTTP path (default: --live-path)")
    ap.add_argument(
        "--out", type=Path, help="directory for manifests.yaml + factory-record.json"
    )
    args = ap.parse_args(argv)
    inputs = infra.load_inputs()
    if args.plan:
        try:
            print(json.dumps(plan(*inputs), indent=2))
        except Refused as exc:
            print(f"REFUSED: {exc}", file=sys.stderr)
            return 2
        return 0
    missing = [
        f
        for f in (
            "node",
            "image",
            "client_id",
            "correlation_id",
            "run_as_user",
            "live_path",
        )
        if not getattr(args, f)
    ]
    if missing:
        ap.error("missing " + ", ".join("--" + m.replace("_", "-") for m in missing))
    try:
        manifests, record = render_node(
            args.node,
            args.image,
            args.client_id,
            args.correlation_id,
            args.namespace,
            *inputs,
            run_as_user=args.run_as_user,
            live_path=args.live_path,
            ready_path=args.ready_path,
        )
    except Refused as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    text = yaml.safe_dump_all(manifests, sort_keys=False)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "manifests.yaml").write_text(text, encoding="utf-8", newline="\n")
        (args.out / "factory-record.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )
        print(f"Wrote {args.out}/manifests.yaml and factory-record.json (not applied)")
    else:
        sys.stdout.write(text)
        print(json.dumps(record, indent=2), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
