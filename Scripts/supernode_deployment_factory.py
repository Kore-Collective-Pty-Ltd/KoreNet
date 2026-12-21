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
CORE_KINDS = {
    "ServiceAccount",
    "Deployment",
    "Service",
    "HorizontalPodAutoscaler",
    "PodDisruptionBudget",
    "NetworkPolicy",
}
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


RELEASE_STRATEGIES = ("canary", "bluegreen")
ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
K8S_NAME_RE = re.compile(r"^[a-z0-9]([-a-z0-9.]*[a-z0-9])?$")


def _env_from_source(env_source: dict | None) -> tuple[list[dict], list[dict]]:
    """Validate a --env-file document into env literals and envFrom/ref blocks.

    The source deployment's configuration is carried by reference:
      env              - plain {name: value} literals from the source pod spec
      envFromSecrets   - whole-secret envFrom secretRef names (optional)
      envFromConfigMaps - whole-configmap envFrom configMapRef names (optional)
      envSecretRefs    - {ENV_NAME: "secret/key"} per-key secret references
    Secret values are never inlined: only names and keys are rendered.
    """
    if not env_source:
        return [], []
    env = []
    for k, v in (env_source.get("env") or {}).items():
        if not ENV_NAME_RE.match(k):
            raise Refused(f"env name {k!r} is not a valid environment variable name")
        env.append({"name": k, "value": str(v)})
    env_from = []
    for name in env_source.get("envFromSecrets") or []:
        if not K8S_NAME_RE.match(name):
            raise Refused(f"envFrom secret name {name!r} is not a valid k8s name")
        env_from.append({"secretRef": {"name": name}})
    for name in env_source.get("envFromConfigMaps") or []:
        if not K8S_NAME_RE.match(name):
            raise Refused(f"envFrom configMap name {name!r} is not a valid k8s name")
        env_from.append({"configMapRef": {"name": name}})
    for k, ref in (env_source.get("envSecretRefs") or {}).items():
        if not ENV_NAME_RE.match(k) or "/" not in str(ref):
            raise Refused(f"envSecretRefs needs ENV_NAME=secret/key entries; got {k!r}")
        secret, _, key = str(ref).partition("/")
        if not K8S_NAME_RE.match(secret) or not key:
            raise Refused(f"envSecretRefs entry {k!r} has bad secret/key {ref!r}")
        env.append(
            {
                "name": k,
                "valueFrom": {"secretKeyRef": {"name": secret, "key": key}},
            }
        )
    return env, env_from


def _features(factory: dict) -> dict:
    return factory.get("features") or {}


def _secret_provider_class(
    name: str, meta: dict, client_id: str, features: dict
) -> dict | None:
    """Azure Key Vault Secrets Store CSI object (secrets referenced, never inline)."""
    spc = (features.get("secretsProvider") or {})
    if not spc.get("keyvaultName"):
        return None
    objects = []
    for obj in spc.get("objects") or []:
        objects.append(
            {
                "objectName": obj["objectName"].format(name=name),
                "objectType": obj.get("objectType", "secret"),
                "objectAlias": obj.get("objectAlias") or obj["objectName"].format(name=name),
            }
        )
    if not objects:
        return None
    lines = ["array:"] + [
        f"  - |\n"
        f"    objectName: {o['objectName']}\n"
        f"    objectType: {o['objectType']}\n"
        f"    objectAlias: {o['objectAlias']}"
        for o in objects
    ]
    return {
        "apiVersion": "secrets-store.csi.x-k8s.io/v1",
        "kind": "SecretProviderClass",
        "metadata": meta,
        "spec": {
            "provider": spc.get("provider", "azure"),
            "parameters": {
                "usePodIdentity": "false",
                "useVMManagedIdentity": spc.get("useVMManagedIdentity", "false"),
                "userAssignedIdentityID": spc.get(
                    "userAssignedIdentityID", client_id
                ),
                "keyvaultName": spc["keyvaultName"],
                "tenantId": spc["tenantId"],
                "objects": "\n".join(lines) + "\n",
            },
        },
    }


def _certificate(
    name: str, meta: dict, node: dict, namespace: str, features: dict
) -> dict | None:
    """cert-manager Certificate for the node's mutual-TLS posture."""
    posture = features.get("identityPosture") or {}
    issuer = posture.get("mtlsIssuer") or {}
    if not issuer.get("name"):
        return None
    dns = [
        name,
        f"{name}.{namespace}.svc",
        f"{name}.{namespace}.svc.cluster.local",
    ]
    if node.get("host"):
        dns.append(node["host"])
    return {
        "apiVersion": "cert-manager.io/v1",
        "kind": "Certificate",
        "metadata": meta,
        "spec": {
            "secretName": name + posture.get("certSecretSuffix", "-mtls"),
            "issuerRef": {
                "kind": issuer.get("kind", "ClusterIssuer"),
                "name": issuer["name"],
            },
            "dnsNames": dns,
            "usages": ["server auth", "client auth"],
            "privateKey": {"rotationPolicy": "Always"},
        },
    }


def _service_monitor(meta: dict, selector_labels: dict, features: dict) -> dict | None:
    obs = features.get("observability") or {}
    smon = obs.get("serviceMonitor") or {}
    if not smon.get("apiVersion"):
        return None
    return {
        "apiVersion": smon["apiVersion"],
        "kind": "ServiceMonitor",
        "metadata": meta,
        "spec": {
            "selector": {"matchLabels": dict(selector_labels)},
            "endpoints": [
                {
                    "port": "http",
                    "path": smon.get("path", "/metrics"),
                    "interval": smon.get("interval", "30s"),
                }
            ],
        },
    }


def _canary(name: str, meta: dict, features: dict, strategy: str) -> dict | None:
    pd = features.get("progressiveDelivery") or {}
    if not pd.get("apiVersion"):
        return None
    cfg = pd.get(strategy) or pd.get("canary") or {}
    analysis = {
        "interval": cfg.get("interval", "60s"),
        "threshold": cfg.get("threshold", 3),
        "metrics": [
            {
                "name": "request-success-rate",
                "thresholdRange": {"min": 99},
                "interval": "1m",
            }
        ],
    }
    if strategy == "bluegreen":
        analysis["iterations"] = cfg.get("iterations", 5)
    else:
        analysis["stepWeights"] = cfg.get("stepWeights", [10, 25, 50])
        analysis["maxWeight"] = cfg.get("maxWeight", 50)
    return {
        "apiVersion": pd["apiVersion"],
        "kind": "Canary",
        "metadata": meta,
        "spec": {
            "targetRef": {"apiVersion": "apps/v1", "kind": "Deployment", "name": name},
            "service": {"port": 80, "targetPort": "http"},
            "analysis": analysis,
        },
    }


def _ingress(
    name: str, meta: dict, node: dict, features: dict, with_ingress: bool
) -> dict | None:
    if not with_ingress or not node.get("host"):
        return None
    ing = features.get("ingress") or {}
    return {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "Ingress",
        "metadata": {
            **meta,
            "annotations": {
                **meta["annotations"],
                "cert-manager.io/cluster-issuer": ing.get(
                    "clusterIssuer", "letsencrypt-prod"
                ),
            },
        },
        "spec": {
            "ingressClassName": ing.get("className", "nginx"),
            "tls": [
                {"hosts": [node["host"]], "secretName": name + "-tls"}
            ],
            "rules": [
                {
                    "host": node["host"],
                    "http": {
                        "paths": [
                            {
                                "path": "/",
                                "pathType": "Prefix",
                                "backend": {
                                    "service": {
                                        "name": name,
                                        "port": {"number": 80},
                                    }
                                },
                            }
                        ]
                    },
                }
            ],
        },
    }


def _sbom_configmap(name: str, meta: dict, manifests: list[dict]) -> dict:
    """CycloneDX SBOM of the rendered manifest set (desired-state SBOM)."""
    components = []
    for m in manifests:
        doc = yaml.safe_dump(m, sort_keys=True)
        components.append(
            {
                "type": "file",
                "name": f"{m['kind']}/{m['metadata']['name']}",
                "hashes": [
                    {"alg": "SHA-256", "content": hashlib.sha256(doc.encode()).hexdigest()}
                ],
            }
        )
    bom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "metadata": {"component": {"type": "application", "name": name}},
        "components": components,
    }
    return {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {**meta, "name": name + "-sbom"},
        "data": {"sbom.json": json.dumps(bom, indent=2, sort_keys=True) + "\n"},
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
    release_strategy: str = "canary",
    sbom_ref: str | None = None,
    signature_ref: str | None = None,
    with_ingress: bool = False,
    target_cluster: str | None = None,
    env_source: dict | None = None,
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
    if release_strategy not in RELEASE_STRATEGIES:
        raise Refused(
            f"release strategy must be one of {', '.join(RELEASE_STRATEGIES)}"
        )
    for label, ref in (("sbom", sbom_ref), ("signature", signature_ref)):
        if ref is not None and not IMAGE_RE.match(ref):
            raise Refused(
                f"{label} ref must be {REGISTRY_HOST}/<repo>@sha256:<64 hex>; got {ref!r}"
            )
    features = _features(factory)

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
        "kubernetes.io/change-cause": f"supernode-factory {factory['version']} {correlation_id}",
    }
    if sbom_ref:
        annotations["korenet.cloud/sbom-ref"] = sbom_ref
    if signature_ref:
        annotations["korenet.cloud/signature-ref"] = signature_ref
    if target_cluster:
        annotations["korenet.cloud/target-cluster"] = target_cluster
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
    posture = features.get("identityPosture") or {}
    spc_cfg = features.get("secretsProvider") or {}
    has_mtls = bool((posture.get("mtlsIssuer") or {}).get("name"))
    has_spc = bool(spc_cfg.get("keyvaultName") and spc_cfg.get("objects"))
    mount_path = spc_cfg.get("mountPath", "/mnt/kv-secrets")
    lick_key_file = f"{mount_path}/lick-hmac-key"
    jwt_key_file = f"{mount_path}/jwt-signing-key"
    cert_secret = name + posture.get("certSecretSuffix", "-mtls")
    app_env, app_env_from = _env_from_source(env_source)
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
                                *(
                                    [
                                        {
                                            "name": "KORENET_JWT_ISSUER",
                                            "value": posture.get("jwtIssuer"),
                                        },
                                        {
                                            "name": "KORENET_JWT_AUDIENCE",
                                            "value": posture.get("jwtAudience"),
                                        },
                                    ]
                                    if posture.get("jwtIssuer")
                                    else []
                                )
                                + (
                                    [
                                        {
                                            "name": "KORENET_MTLS_CERT_FILE",
                                            "value": "/tls/tls.crt",
                                        },
                                        {
                                            "name": "KORENET_MTLS_KEY_FILE",
                                            "value": "/tls/tls.key",
                                        },
                                    ]
                                    if has_mtls
                                    else []
                                )
                                + (
                                    [
                                        {
                                            "name": "KORENET_LICK_KEY_FILE",
                                            "value": lick_key_file,
                                        },
                                        {
                                            "name": "KORENET_JWT_KEY_FILE",
                                            "value": jwt_key_file,
                                        },
                                    ]
                                    if has_spc
                                    else []
                                )
                                + app_env,
                            ],
                            **({"envFrom": app_env_from} if app_env_from else {}),
                            "volumeMounts": (
                                [
                                    {
                                        "name": "tls",
                                        "mountPath": "/tls",
                                        "readOnly": True,
                                    }
                                ]
                                if has_mtls
                                else []
                            )
                            + (
                                [
                                    {
                                        "name": "kv-secrets",
                                        "mountPath": mount_path,
                                        "readOnly": True,
                                    }
                                ]
                                if has_spc
                                else []
                            )
                            + [
                                {
                                    "name": "tmp",
                                    "mountPath": "/tmp",
                                }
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
                    "volumes": (
                        [
                            {"name": "tmp", "emptyDir": {"sizeLimit": "64Mi"}},
                            {"name": "tls", "secret": {"secretName": cert_secret}}
                        ]
                        if has_mtls
                        else [{"name": "tmp", "emptyDir": {"sizeLimit": "64Mi"}}]
                    )
                    + (
                        [
                            {
                                "name": "kv-secrets",
                                "csi": {
                                    "driver": "secrets-store.csi.k8s.io",
                                    "readOnly": True,
                                    "volumeAttributes": {"secretProviderClass": name},
                                },
                            }
                        ]
                        if has_spc
                        else []
                    ),
                },
            },
        },
    }
    topo = infra.topology(registry, factory)
    peers = [
        _peer_selector(p, factory, placement, namespace) for p in _peers(node_id, topo)
    ]
    infra_namespaces = [
        {"namespaceSelector": _ns(ns)}
        for ns in features.get("allowedNamespaces") or []
    ]
    netpol = {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "NetworkPolicy",
        "metadata": meta,
        "spec": {
            "podSelector": selector,
            "policyTypes": ["Ingress", "Egress"],
            "ingress": [
                *(
                    [{"from": peers, "ports": [{"protocol": "TCP", "port": port}]}]
                    if peers
                    else []
                ),
                *(
                    [
                        {
                            "from": infra_namespaces,
                            "ports": [{"protocol": "TCP", "port": port}],
                        }
                    ]
                    if infra_namespaces
                    else []
                ),
            ],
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
                *(
                    [
                        {
                            "ports": [
                                {"protocol": "TCP", "port": p}
                                for p in (
                                    features.get("dataPlaneEgress") or {}
                                ).get("tcpPorts")
                                or []
                            ],
                        }
                    ]
                    if (features.get("dataPlaneEgress") or {}).get("enabled")
                    and (features.get("dataPlaneEgress") or {}).get("tcpPorts")
                    else []
                ),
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
    extras = [
        _secret_provider_class(name, meta, client_id, features),
        _certificate(name, meta, node, namespace, features),
        _service_monitor(meta, selector["matchLabels"], features),
        _canary(name, meta, features, release_strategy),
        _ingress(name, meta, node, features, with_ingress),
    ]
    manifests = (
        manifests[:1]
        + [m for m in extras[:2] if m]
        + manifests[1:]
        + [m for m in extras[2:] if m]
    )
    manifests = [m for m in manifests if m["kind"] != "NetworkPolicy"] + [
        _sbom_configmap(name, meta, manifests),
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
        "releaseStrategy": release_strategy,
        "sbomRef": sbom_ref,
        "signatureRef": signature_ref,
        "targetCluster": target_cluster,
        "mtlsIssuer": (posture.get("mtlsIssuer") or {}).get("name"),
        "keyvaultName": spc_cfg.get("keyvaultName"),
        "ingressHost": node.get("host") if with_ingress else None,
        "appEnvLiteralCount": sum(1 for e in app_env if "value" in e),
        "appEnvFromCount": len(app_env_from),
        "appSecretRefCount": sum(1 for e in app_env if "valueFrom" in e),
        "features": [
            m["kind"] for m in manifests if m["kind"] not in CORE_KINDS
        ],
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
    ap.add_argument("--port", type=int, default=8080, help="container HTTP port")
    ap.add_argument(
        "--release-strategy",
        choices=RELEASE_STRATEGIES,
        default="canary",
        help="Flagger rollout shape rendered for the node",
    )
    ap.add_argument(
        "--sbom-ref",
        help="digest-pinned ACR ref of the image SBOM artifact (recorded as annotation)",
    )
    ap.add_argument(
        "--signature-ref",
        help="digest-pinned ACR ref of the cosign signature (recorded as annotation)",
    )
    ap.add_argument(
        "--with-ingress",
        action="store_true",
        help="render an Ingress for the node's declared host (opt-in)",
    )
    ap.add_argument(
        "--cluster", help="target cluster id recorded on the rendered bundle"
    )
    ap.add_argument(
        "--env-file",
        type=Path,
        help=(
            "JSON file carrying the node's app config by reference: "
            '{"env": {"NAME": "value"}, "envFromSecrets": [name], '
            '"envFromConfigMaps": [name], "envSecretRefs": {"ENV": "secret/key"}}'
        ),
    )
    ap.add_argument(
        "--all-clusters",
        action="store_true",
        help="render one bundle per OBSERVED+DECLARED placement cluster under --out",
    )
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

    env_source = None
    if args.env_file:
        try:
            env_source = json.loads(args.env_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            ap.error(f"--env-file unreadable: {exc}")

    def render(out_dir: Path | None, cluster: str | None) -> int:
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
                port=args.port,
                release_strategy=args.release_strategy,
                sbom_ref=args.sbom_ref,
                signature_ref=args.signature_ref,
                with_ingress=args.with_ingress,
                target_cluster=cluster,
                env_source=env_source,
            )
        except Refused as exc:
            print(f"REFUSED: {exc}", file=sys.stderr)
            return 2
        text = yaml.safe_dump_all(manifests, sort_keys=False)
        if out_dir:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "manifests.yaml").write_text(
                text, encoding="utf-8", newline="\n"
            )
            (out_dir / "factory-record.json").write_text(
                json.dumps(record, indent=2) + "\n", encoding="utf-8"
            )
            print(
                f"Wrote {out_dir}/manifests.yaml and factory-record.json (not applied)"
            )
        else:
            sys.stdout.write(text)
            print(json.dumps(record, indent=2), file=sys.stderr)
        return 0

    if args.all_clusters:
        placement = inputs[2]
        if not args.out:
            ap.error("--all-clusters requires --out")
        rc = 0
        for c in placement.get("clusters") or []:
            rc = render(args.out / c["id"], c["id"])
            if rc:
                return rc
        return rc
    return render(args.out, args.cluster)


if __name__ == "__main__":
    sys.exit(main())
