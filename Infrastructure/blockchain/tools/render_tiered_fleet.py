#!/usr/bin/env python3
"""Render and validate the governed tiered per-chain validator/core manifests.

Model: 110 chains in three tiers (10 critical / 30 important / 70 standard).
Validators: 7/5/3 per chain -> 430 total, split across eastus2/japaneast/
australiaeast as 3-2-2 / 2-2-1 / 1-1-1. Core nodes: 3/2/1 per chain per region
-> 480 total. Tier-1 validators are planned signing quorums rendered with
consensusSigning DISABLED; admission stays gated on
config/blockchain/supersonic-validator-fleet.v1.yaml mandatoryGates.

Fail-closed: any mismatch in catalogue, tier lists, allocations, totals or
signing posture yields status BLOCKED and no manifest is considered ready.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parents[3]
CATALOGUE_PATH = ROOT / "Infrastructure/blockchain/mainnets-110.yaml"
TIERS_PATH = ROOT / "config/fleet/universal-chain-tiers.omegafinal.yaml"
VALIDATOR_ALLOCATION_PATH = (
    ROOT / "config/fleet/per-chain-validator-allocation.omegafinal.yaml"
)
CORE_ALLOCATION_PATH = ROOT / "config/fleet/per-chain-core-allocation.omegafinal.yaml"
RUNTIME_CONFIG_PATH = ROOT / "config/fleet/universal-node-runtime.omegafinal.yaml"
GATE_REFERENCE = "config/blockchain/supersonic-validator-fleet.v1.yaml"

CLIENT_ID_PATTERN = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
)
KOREID_PATTERN = re.compile(r"^KID-[A-Z0-9]+-[A-Z0-9]+-[0-9]{8}-[A-F0-9]{16}$")
IMAGE_REFERENCE_PATTERN = re.compile(
    r"^(?P<registry>[a-z0-9][a-z0-9.-]*\.[a-z]{2,})/(?P<repository>universal-core|universal-validator)@sha256:[a-f0-9]{64}$"
)
NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")

REQUESTED_MAINNETS = 110
TIER_ORDER = ("tier1", "tier2", "tier3")
EXPECTED_TIER_SIZES = {"tier1": 10, "tier2": 30, "tier3": 70}
EXPECTED_VALIDATORS_PER_CHAIN = {"tier1": 7, "tier2": 5, "tier3": 3}
EXPECTED_CORES_PER_REGION = {"tier1": 3, "tier2": 2, "tier3": 1}
EXPECTED_VALIDATOR_SPLIT = {
    "tier1": {"eastus2": 3, "japaneast": 2, "australiaeast": 2},
    "tier2": {"eastus2": 2, "japaneast": 2, "australiaeast": 1},
    "tier3": {"eastus2": 1, "japaneast": 1, "australiaeast": 1},
}
EXPECTED_TOTAL_VALIDATORS = 430
EXPECTED_TOTAL_CORE_NODES = 480
CORE_REGIONS = ("eastus2", "japaneast", "australiaeast")
VALIDATOR_NAMESPACE = "universal-validators"
CORE_NAMESPACE = "universal-core-mesh"

# Per-chain archive storage (Ti). From UNIVERSAL_ARCHITECTURE.md where known,
# tier default otherwise.
STORAGE_TIB_KNOWN = {
    "bitcoin": 16,
    "ethereum": 8,
    "binance_smart_chain": 4,
    "polygon": 4,
    "tron": 2,
    "avalanche": 2,
    "arbitrum_one": 2,
    "korechain": 4,
}
STORAGE_TIB_BY_TIER = {"tier1": 4, "tier2": 2, "tier3": 1}

CORE_POD_RESOURCES = {
    "requests": {"cpu": "4.5", "memory": "9Gi"},
    "limits": {"cpu": "8", "memory": "16Gi"},
}
VALIDATOR_POD_RESOURCES = {
    "tier1": {
        "requests": {"cpu": "1", "memory": "2Gi"},
        "limits": {"cpu": "4", "memory": "8Gi"},
    },
    "default": {
        "requests": {"cpu": "500m", "memory": "1Gi"},
        "limits": {"cpu": "2", "memory": "4Gi"},
    },
}


def chain_tier_map(tiers: dict[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    for tier in TIER_ORDER:
        for chain in tiers["tiers"][tier]["chains"]:
            result[chain] = tier
    return result


def storage_tib(chain: str, tier: str) -> int:
    return STORAGE_TIB_KNOWN.get(chain, STORAGE_TIB_BY_TIER[tier])


def load_inputs() -> (
    tuple[
        dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]
    ]
):
    catalogue = yaml.safe_load(CATALOGUE_PATH.read_text(encoding="utf-8-sig"))
    tiers = yaml.safe_load(TIERS_PATH.read_text(encoding="utf-8"))
    validator_allocation = yaml.safe_load(
        VALIDATOR_ALLOCATION_PATH.read_text(encoding="utf-8")
    )
    core_allocation = yaml.safe_load(CORE_ALLOCATION_PATH.read_text(encoding="utf-8"))
    runtime = yaml.safe_load(RUNTIME_CONFIG_PATH.read_text(encoding="utf-8"))
    return catalogue, tiers, validator_allocation, core_allocation, runtime


def validate_catalogue(catalogue: dict[str, Any]) -> tuple[list[str], list[str]]:
    blockers: list[str] = []
    mainnets = catalogue.get("mainnets", []) if isinstance(catalogue, dict) else []
    names = [entry.get("name") for entry in mainnets if isinstance(entry, dict)]
    if len(names) != REQUESTED_MAINNETS:
        blockers.append(
            f"mainnet catalogue contains {len(names)} records, requested target is {REQUESTED_MAINNETS}"
        )
    if len(set(names)) != len(names):
        blockers.append("mainnet catalogue contains duplicate names")
    for entry in mainnets:
        name = entry.get("name")
        if not isinstance(name, str) or not NAME_PATTERN.fullmatch(name):
            blockers.append(f"mainnet name is not DNS/label safe: {name!r}")
        endpoint = entry.get("rpc_url")
        if not endpoint:
            blockers.append(f"mainnet {name} has no verified RPC endpoint")
        elif "example.com" in str(endpoint).lower():
            blockers.append(f"mainnet {name} uses a placeholder RPC endpoint")
    return names, blockers


def validate_tiers(tiers: dict[str, Any], catalogue_names: list[str]) -> list[str]:
    blockers: list[str] = []
    if (
        not isinstance(tiers, dict)
        or tiers.get("schema") != "korenet.universal-chain-tiers/v1"
    ):
        return ["tier assignment schema is invalid"]
    if tiers.get("mode") != "FAIL_CLOSED":
        blockers.append("tier assignment must be fail-closed")
    tier_block = tiers.get("tiers", {})
    seen: list[str] = []
    for tier in TIER_ORDER:
        spec = tier_block.get(tier)
        if not isinstance(spec, dict):
            blockers.append(f"tier {tier} definition is missing")
            continue
        chains = spec.get("chains", [])
        if len(chains) != EXPECTED_TIER_SIZES[tier]:
            blockers.append(
                f"tier {tier} has {len(chains)} chains, expected {EXPECTED_TIER_SIZES[tier]}"
            )
        if spec.get("validatorsPerChain") != EXPECTED_VALIDATORS_PER_CHAIN[tier]:
            blockers.append(
                f"tier {tier} validatorsPerChain mismatch: {spec.get('validatorsPerChain')}"
            )
        if spec.get("coreNodesPerRegionPerChain") != EXPECTED_CORES_PER_REGION[tier]:
            blockers.append(
                f"tier {tier} coreNodesPerRegionPerChain mismatch: {spec.get('coreNodesPerRegionPerChain')}"
            )
        policy = spec.get("signingPolicy", {})
        if tier == "tier1":
            if spec.get("validatorType") != "SIGNING_QUORUM_PLANNED":
                blockers.append("tier1 validatorType must be SIGNING_QUORUM_PLANNED")
            if (
                policy.get("consensusSigning") != "DISABLED"
                or policy.get("gateReference") != GATE_REFERENCE
            ):
                blockers.append(
                    "tier1 signing policy must be DISABLED and reference the mandatoryGates record"
                )
        else:
            if spec.get("validatorType") != "NON_SIGNING_ADAPTER":
                blockers.append(
                    f"tier {tier} validatorType must be NON_SIGNING_ADAPTER"
                )
            if policy.get("consensusSigning") != "NEVER":
                blockers.append(f"tier {tier} must never sign")
        seen.extend(chains)
    if sorted(seen) != sorted(catalogue_names):
        missing = set(catalogue_names) - set(seen)
        extra = set(seen) - set(catalogue_names)
        if missing:
            blockers.append(
                f"tier lists do not cover catalogue chains: {sorted(missing)}"
            )
        if extra:
            blockers.append(f"tier lists reference unknown chains: {sorted(extra)}")
        if len(seen) != len(set(seen)):
            blockers.append("a chain appears in more than one tier")
    if (tiers.get("totals") or {}).get("validators") != EXPECTED_TOTAL_VALIDATORS:
        blockers.append("tier totals.validators is not 430")
    if (tiers.get("totals") or {}).get("coreNodes") != EXPECTED_TOTAL_CORE_NODES:
        blockers.append("tier totals.coreNodes is not 480")
    split = (tiers.get("regions") or {}).get("validatorReplicaSplit", {})
    if split != EXPECTED_VALIDATOR_SPLIT:
        blockers.append(
            "validatorReplicaSplit does not match the approved 3-2-2/2-2-1/1-1-1 matrix"
        )
    return blockers


def validate_validator_allocation(
    allocation: dict[str, Any], tiers: dict[str, Any], catalogue_names: list[str]
) -> list[str]:
    blockers: list[str] = []
    if (
        not isinstance(allocation, dict)
        or allocation.get("schema") != "korenet.per-chain-validator-allocation/v1"
    ):
        return ["per-chain validator allocation schema is invalid"]
    if (
        allocation.get("mode") != "OBSERVE"
        or allocation.get("financialAuthority") is not False
    ):
        blockers.append(
            "validator allocation must be OBSERVE with financialAuthority=false"
        )
    regions = allocation.get("regions", {})
    if set(regions) != set(CORE_REGIONS):
        blockers.append(
            f"validator allocation regions must be exactly {sorted(CORE_REGIONS)}"
        )
        return blockers
    tier_map = chain_tier_map(tiers)
    total = 0
    for region, spec in regions.items():
        validators = spec.get("validators", {})
        if set(validators) != set(catalogue_names):
            blockers.append(
                f"region {region} validator set does not cover all 110 chains"
            )
            continue
        for chain, replicas in validators.items():
            expected = EXPECTED_VALIDATOR_SPLIT[tier_map[chain]][region]
            if replicas != expected:
                blockers.append(
                    f"{region}/{chain}: {replicas} replicas, expected {expected}"
                )
            total += replicas
        if spec.get("replicas") != sum(validators.values()):
            blockers.append(
                f"region {region} replicas field does not match per-chain sum"
            )
    if (
        total != EXPECTED_TOTAL_VALIDATORS
        or allocation.get("totalValidatorReplicas") != EXPECTED_TOTAL_VALIDATORS
    ):
        blockers.append(
            f"validator replica total is {total}, expected {EXPECTED_TOTAL_VALIDATORS}"
        )
    return blockers


def validate_core_allocation(
    allocation: dict[str, Any], tiers: dict[str, Any], catalogue_names: list[str]
) -> list[str]:
    blockers: list[str] = []
    if (
        not isinstance(allocation, dict)
        or allocation.get("schema") != "korenet.per-chain-core-allocation/v1"
    ):
        return ["per-chain core allocation schema is invalid"]
    if (
        allocation.get("mode") != "OBSERVE"
        or allocation.get("financialAuthority") is not False
    ):
        blockers.append("core allocation must be OBSERVE with financialAuthority=false")
    if allocation.get("coreNodesPerRegionByTier") != EXPECTED_CORES_PER_REGION:
        blockers.append("coreNodesPerRegionByTier does not match 3/2/1")
    regions = allocation.get("regions", [])
    if [r.get("region") for r in regions] != list(CORE_REGIONS):
        blockers.append(f"core allocation regions must be {list(CORE_REGIONS)}")
        return blockers
    tier_map = chain_tier_map(tiers)
    total = 0
    for entry in regions:
        region = entry.get("region")
        if not entry.get("workloadIdentityEnabled") or not entry.get("oidcIssuer"):
            blockers.append(f"core region {region} lacks Workload Identity evidence")
        if not entry.get("premiumZrsFileStorage"):
            blockers.append(f"core region {region} lacks Premium ZRS FileStorage")
        nodes = entry.get("coreNodes", {})
        if set(nodes) != set(catalogue_names):
            blockers.append(f"region {region} core set does not cover all 110 chains")
            continue
        for chain, count in nodes.items():
            expected = EXPECTED_CORES_PER_REGION[tier_map[chain]]
            if count != expected:
                blockers.append(
                    f"{region}/{chain}: {count} core nodes, expected {expected}"
                )
            total += count
        if entry.get("regionTotal") != sum(nodes.values()):
            blockers.append(f"region {region} regionTotal does not match per-chain sum")
    if (
        total != EXPECTED_TOTAL_CORE_NODES
        or allocation.get("totalCoreNodes") != EXPECTED_TOTAL_CORE_NODES
    ):
        blockers.append(
            f"core node total is {total}, expected {EXPECTED_TOTAL_CORE_NODES}"
        )
    return blockers


def validate_runtime(runtime: dict[str, Any]) -> list[str]:
    if (
        not isinstance(runtime, dict)
        or runtime.get("schema") != "korenet.universal-node-runtime/v1"
    ):
        return ["universal node runtime configuration schema is invalid"]
    for name in ("universalCore", "universalNode", "universalValidator"):
        profile = (runtime.get("supersonic") or {}).get(name)
        if not isinstance(profile, dict) or set(profile) != {
            "profile",
            "parallelism",
            "cacheMiB",
        }:
            return [f"Supersonic profile is incomplete: {name}"]
    return []


def catalogue_configmap(namespace: str, catalogue_text: str) -> dict[str, Any]:
    return {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {
            "name": "universal-mainnet-catalog",
            "namespace": namespace,
            "labels": {"app.kubernetes.io/part-of": "universal-node-mesh"},
        },
        "data": {"mainnets-110.yaml": catalogue_text},
    }


def namespace_doc(name: str, region: str) -> dict[str, Any]:
    return {
        "apiVersion": "v1",
        "kind": "Namespace",
        "metadata": {
            "name": name,
            "labels": {
                "app.kubernetes.io/part-of": "universal-node-mesh",
                "korenet.cloud/mesh": "quantum-sovereign",
                "korenet.cloud/region": region,
            },
        },
    }


def service_account_doc(name: str, namespace: str, client_id: str) -> dict[str, Any]:
    return {
        "apiVersion": "v1",
        "kind": "ServiceAccount",
        "metadata": {
            "name": name,
            "namespace": namespace,
            "annotations": {"azure.workload.identity/client-id": client_id},
            "labels": {"azure.workload.identity/use": "true"},
        },
    }


def validator_deployment(
    chain: str,
    tier: str,
    region: str,
    replicas: int,
    image: str,
    rpc_url: str,
    supersonic: dict[str, Any],
) -> dict[str, Any]:
    app = f"{chain.replace('_', '-')}-validator"
    profile = supersonic["universalValidator"]
    resources = VALIDATOR_POD_RESOURCES.get(tier, VALIDATOR_POD_RESOURCES["default"])
    labels = {
        "app.kubernetes.io/name": app,
        "app.kubernetes.io/part-of": "universal-node-mesh",
        "chain": chain,
        "korenet.cloud/tier": tier,
        "korenet.cloud/region": region,
        "azure.workload.identity/use": "true",
    }
    annotations: dict[str, str] = {}
    pod_spec: dict[str, Any] = {
        "serviceAccountName": "universal-validator",
        "topologySpreadConstraints": [
            {
                "maxSkew": 1,
                "topologyKey": "topology.kubernetes.io/zone",
                "whenUnsatisfiable": "ScheduleAnyway",
                "labelSelector": {"matchLabels": {"app.kubernetes.io/name": app}},
            }
        ],
        # Dedicated tainted pool per capacity/remediation-proposal.yaml (uvval).
        # Pods stay Pending until that pool exists — correct fail-closed
        # behaviour under Gate 1 (capacity): never spill validators onto
        # shared capacity.
        "nodeSelector": {"korenet.cloud/workload": "universal-validator"},
        "tolerations": [
            {
                "key": "korenet.cloud/workload",
                "operator": "Equal",
                "value": "universal-validator",
                "effect": "NoSchedule",
            }
        ],
    }
    if tier == "tier1":
        labels["korenet.cloud/signing-quorum"] = "planned"
        annotations["korenet.cloud/signing-gate"] = GATE_REFERENCE
        # Gate 6 (pdbAndSpread): T1 quorum validators get hard spread —
        # DoNotSchedule across zones plus required pod anti-affinity on
        # hostname so no two quorum members share a node. Correct only once
        # the capacity gate passes; schedulability is a deployment-time
        # precondition, not a render-time property.
        pod_spec["topologySpreadConstraints"][0]["whenUnsatisfiable"] = "DoNotSchedule"
        pod_spec["affinity"] = {
            "podAntiAffinity": {
                "requiredDuringSchedulingIgnoredDuringExecution": [
                    {
                        "topologyKey": "kubernetes.io/hostname",
                        "labelSelector": {
                            "matchLabels": {"app.kubernetes.io/name": app}
                        },
                    }
                ],
            },
        }
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {
            "name": app,
            "namespace": VALIDATOR_NAMESPACE,
            "labels": labels,
            "annotations": annotations,
        },
        "spec": {
            "replicas": replicas,
            "strategy": {
                "type": "RollingUpdate",
                "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1},
            },
            "selector": {"matchLabels": {"app.kubernetes.io/name": app}},
            "template": {
                "metadata": {"labels": labels, "annotations": annotations},
                "spec": {
                    **pod_spec,
                    "containers": [
                        {
                            "name": "validator",
                            "image": image,
                            "env": [
                                {"name": "CHAIN_TYPE", "value": chain.upper()},
                                {
                                    "name": "VALIDATOR_MODE",
                                    "value": (
                                        "PLANNED_QUORUM_OBSERVE"
                                        if tier == "tier1"
                                        else "ATTESTATION"
                                    ),
                                },
                                {"name": "CONSENSUS_SIGNING", "value": "disabled"},
                                {"name": "FINANCIAL_AUTHORITY", "value": "false"},
                                {"name": "CHAIN_RPC_ENDPOINT", "value": rpc_url},
                                {"name": "MESH_REGION", "value": region},
                                {"name": "SUPERSONIC_ENABLED", "value": "true"},
                                {
                                    "name": "SUPERSONIC_PROFILE",
                                    "value": str(profile["profile"]),
                                },
                                {
                                    "name": "SUPERSONIC_PARALLELISM",
                                    "value": str(profile["parallelism"]),
                                },
                                {
                                    "name": "SUPERSONIC_CACHE_MIB",
                                    "value": str(profile["cacheMiB"]),
                                },
                            ],
                            "ports": [
                                {"containerPort": 8080, "name": "http"},
                                {"containerPort": 50051, "name": "grpc"},
                            ],
                            "resources": resources,
                            "readinessProbe": {
                                "httpGet": {"path": "/health", "port": "http"},
                                "initialDelaySeconds": 30,
                                "periodSeconds": 30,
                            },
                            "livenessProbe": {
                                "httpGet": {"path": "/health", "port": "http"},
                                "initialDelaySeconds": 60,
                                "periodSeconds": 60,
                            },
                        }
                    ],
                },
            },
        },
    }


def validator_pdb(chain: str, replicas: int) -> dict[str, Any]:
    app = f"{chain.replace('_', '-')}-validator"
    return {
        "apiVersion": "policy/v1",
        "kind": "PodDisruptionBudget",
        "metadata": {"name": app, "namespace": VALIDATOR_NAMESPACE},
        "spec": {
            "maxUnavailable": 1,
            "selector": {"matchLabels": {"app.kubernetes.io/name": app}},
        },
    }


def core_statefulset(
    chain: str,
    tier: str,
    region: str,
    replicas: int,
    image: str,
    rpc_url: str,
    supersonic: dict[str, Any],
    requires_dedicated_pool: bool,
) -> dict[str, Any]:
    app = f"{chain.replace('_', '-')}-core"
    profile = supersonic["universalCore"]
    storage = storage_tib(chain, tier)
    labels = {
        "app.kubernetes.io/name": app,
        "app.kubernetes.io/part-of": "universal-node-mesh",
        "chain": chain,
        "korenet.cloud/tier": tier,
        "korenet.cloud/region": region,
        "azure.workload.identity/use": "true",
    }
    spec: dict[str, Any] = {
        "serviceAccountName": "universal-node",
        "topologySpreadConstraints": [
            {
                "maxSkew": 1,
                "topologyKey": "topology.kubernetes.io/zone",
                "whenUnsatisfiable": "ScheduleAnyway",
                "labelSelector": {"matchLabels": {"app.kubernetes.io/name": app}},
            }
        ],
        "containers": [
            {
                "name": "core",
                "image": image,
                "env": [
                    {"name": "CHAIN_TYPE", "value": chain.upper()},
                    {"name": "CORE_MODE", "value": "OBSERVE"},
                    {"name": "FINANCIAL_AUTHORITY", "value": "false"},
                    {"name": "CHAIN_RPC_ENDPOINT", "value": rpc_url},
                    {"name": "MESH_REGION", "value": region},
                    {"name": "SUPERSONIC_ENABLED", "value": "true"},
                    {"name": "SUPERSONIC_PROFILE", "value": str(profile["profile"])},
                    {
                        "name": "SUPERSONIC_PARALLELISM",
                        "value": str(profile["parallelism"]),
                    },
                    {"name": "SUPERSONIC_CACHE_MIB", "value": str(profile["cacheMiB"])},
                ],
                "ports": [{"containerPort": 8545, "name": "rpc"}],
                "resources": CORE_POD_RESOURCES,
                "volumeMounts": [{"name": "chain-data", "mountPath": "/var/lib/chain"}],
            }
        ],
    }
    if requires_dedicated_pool:
        spec["nodeSelector"] = {"korenet.cloud/workload": "universal-core"}
        spec["tolerations"] = [
            {
                "key": "korenet.cloud/workload",
                "operator": "Equal",
                "value": "universal-core",
                "effect": "NoSchedule",
            }
        ]
    return {
        "apiVersion": "apps/v1",
        "kind": "StatefulSet",
        "metadata": {"name": app, "namespace": CORE_NAMESPACE, "labels": labels},
        "spec": {
            "serviceName": app,
            "replicas": replicas,
            "selector": {"matchLabels": {"app.kubernetes.io/name": app}},
            "template": {"metadata": {"labels": labels}, "spec": spec},
            "volumeClaimTemplates": [
                {
                    "metadata": {"name": "chain-data"},
                    "spec": {
                        "accessModes": ["ReadWriteOnce"],
                        "storageClassName": "azurefile-csi-premium-zrs-retain",
                        "resources": {"requests": {"storage": f"{storage}Ti"}},
                    },
                }
            ],
        },
    }


def headless_service(app: str, namespace: str) -> dict[str, Any]:
    return {
        "apiVersion": "v1",
        "kind": "Service",
        "metadata": {
            "name": app,
            "namespace": namespace,
            "labels": {"app.kubernetes.io/name": app},
        },
        "spec": {
            "clusterIP": "None",
            "selector": {"app.kubernetes.io/name": app},
            "ports": [{"name": "rpc", "port": 8545, "targetPort": "rpc"}],
        },
    }


def service_monitor(
    app: str, namespace: str, port: str, chain: str, tier: str
) -> dict[str, Any]:
    """Gate 9 (observability): scrape config for Service-backed core workloads.

    Selecting a named monitor only produces data once the workload serves
    /metrics on that port — recorded as a verification item, not asserted.
    """
    return {
        "apiVersion": "monitoring.coreos.com/v1",
        "kind": "ServiceMonitor",
        "metadata": {
            "name": app,
            "namespace": namespace,
            "labels": {
                "app.kubernetes.io/part-of": "universal-node-mesh",
                "chain": chain,
                "korenet.cloud/tier": tier,
                "release": "prometheus",
            },
        },
        "spec": {
            "selector": {"matchLabels": {"app.kubernetes.io/name": app}},
            "endpoints": [{"port": port, "interval": "15s", "path": "/metrics"}],
        },
    }


def pod_monitor(
    app: str, namespace: str, port: str, chain: str, tier: str
) -> dict[str, Any]:
    """Gate 9: scrape config for validators — Deployments with no Service."""
    return {
        "apiVersion": "monitoring.coreos.com/v1",
        "kind": "PodMonitor",
        "metadata": {
            "name": app,
            "namespace": namespace,
            "labels": {
                "app.kubernetes.io/part-of": "universal-node-mesh",
                "chain": chain,
                "korenet.cloud/tier": tier,
                "release": "prometheus",
            },
        },
        "spec": {
            "selector": {"matchLabels": {"app.kubernetes.io/name": app}},
            "podMetricsEndpoints": [
                {"port": port, "interval": "15s", "path": "/metrics"}
            ],
        },
    }


TIER1_ALERT_RULES = [
    {
        "alert": "ChainHeadStalled",
        "expr": "rate(chain_head_height[10m]) == 0",
        "for": "10m",
        "labels": {"severity": "critical"},
        "annotations": {"summary": "Chain head not advancing for {{ $labels.chain }}"},
    },
    {
        "alert": "QuorumParticipationDrop",
        "expr": "quorum_participation_ratio < 0.667",
        "for": "5m",
        "labels": {"severity": "critical"},
        "annotations": {
            "summary": "Quorum participation below 2/3 for {{ $labels.chain }}"
        },
    },
    {
        "alert": "FinalityLag",
        "expr": "chain_head_height - chain_finalized_height > 128",
        "for": "15m",
        "labels": {"severity": "high"},
        "annotations": {"summary": "Finality lagging head for {{ $labels.chain }}"},
    },
    {
        "alert": "PeerCountLow",
        "expr": "chain_peer_count < 3",
        "for": "10m",
        "labels": {"severity": "high"},
        "annotations": {"summary": "Peer count low for {{ $labels.chain }}"},
    },
    {
        "alert": "DiskUsagePredicted",
        "expr": "kubelet_volume_stats_used_bytes / kubelet_volume_stats_capacity_bytes > 0.80",
        "for": "30m",
        "labels": {"severity": "medium"},
        "annotations": {"summary": "PVC >80% full for {{ $labels.chain }}"},
    },
    {
        "alert": "ChainMetricsAbsent",
        "expr": 'absent(up{job=~".*-validator.*"} == 1)',
        "for": "15m",
        "labels": {"severity": "high"},
        "annotations": {
            "summary": "No metrics being scraped for validator fleet (self-observing check)"
        },
    },
]


def tier1_prometheus_rule(region: str) -> dict[str, Any]:
    """Gate 9: alert surface for the T1 signing-quorum fleet."""
    return {
        "apiVersion": "monitoring.coreos.com/v1",
        "kind": "PrometheusRule",
        "metadata": {
            "name": "tier1-chain-alerts",
            "namespace": VALIDATOR_NAMESPACE,
            "labels": {
                "app.kubernetes.io/part-of": "universal-node-mesh",
                "korenet.cloud/region": region,
                "release": "prometheus",
            },
        },
        "spec": {"groups": [{"name": f"tier1-{region}", "rules": TIER1_ALERT_RULES}]},
    }


def render(args: argparse.Namespace) -> dict[str, Any]:
    catalogue, tiers, validator_allocation, core_allocation, runtime = load_inputs()
    catalogue_text = CATALOGUE_PATH.read_text(encoding="utf-8-sig")

    catalogue_names, blockers = validate_catalogue(catalogue)
    blockers.extend(validate_tiers(tiers, catalogue_names))
    blockers.extend(
        validate_validator_allocation(validator_allocation, tiers, catalogue_names)
    )
    blockers.extend(validate_core_allocation(core_allocation, tiers, catalogue_names))
    blockers.extend(validate_runtime(runtime))

    chain_meta = {e["name"]: e for e in catalogue.get("mainnets", [])}
    tier_map = chain_tier_map(tiers)
    supersonic = runtime["supersonic"]
    advisories = {
        e["name"]: e["status"]
        for e in catalogue.get("mainnets", [])
        if isinstance(e, dict) and e.get("status")
    }

    output_dir = Path(args.output_dir).resolve() / "tiered-fleet"
    output_dir.mkdir(parents=True, exist_ok=True)

    validator_files: list[str] = []
    core_files: list[str] = []
    validator_total = 0
    core_total = 0
    core_index = {
        entry["region"]: entry for entry in core_allocation.get("regions", [])
    }

    for region in CORE_REGIONS:
        cluster = validator_allocation["regions"][region]["cluster"]
        vdocs: list[dict[str, Any]] = [
            namespace_doc(VALIDATOR_NAMESPACE, region),
            service_account_doc(
                "universal-validator", VALIDATOR_NAMESPACE, args.client_id
            ),
            catalogue_configmap(VALIDATOR_NAMESPACE, catalogue_text),
        ]
        for chain, replicas in validator_allocation["regions"][region][
            "validators"
        ].items():
            tier = tier_map[chain]
            vdocs.append(
                validator_deployment(
                    chain,
                    tier,
                    region,
                    replicas,
                    args.validator_image,
                    str(chain_meta[chain]["rpc_url"]),
                    supersonic,
                )
            )
            vdocs.append(validator_pdb(chain, replicas))
            vdocs.append(
                pod_monitor(
                    f"{chain.replace('_', '-')}-validator",
                    VALIDATOR_NAMESPACE,
                    "http",
                    chain,
                    tier,
                )
            )
            validator_total += replicas
        vdocs.append(tier1_prometheus_rule(region))
        vpath = output_dir / f"validators-{region}.yaml"
        vpath.write_text(
            "\n---\n".join(yaml.safe_dump(d, sort_keys=False) for d in vdocs),
            encoding="utf-8",
        )
        validator_files.append(str(vpath))

        cdocs: list[dict[str, Any]] = [
            namespace_doc(CORE_NAMESPACE, region),
            service_account_doc("universal-node", CORE_NAMESPACE, args.client_id),
            catalogue_configmap(CORE_NAMESPACE, catalogue_text),
        ]
        core_entry = core_index.get(region, {})
        for chain, count in core_entry.get("coreNodes", {}).items():
            tier = tier_map[chain]
            cdocs.append(
                headless_service(f"{chain.replace('_', '-')}-core", CORE_NAMESPACE)
            )
            cdocs.append(
                core_statefulset(
                    chain,
                    tier,
                    region,
                    count,
                    args.core_image,
                    str(chain_meta[chain]["rpc_url"]),
                    supersonic,
                    bool(core_entry.get("requiresDedicatedPool")),
                )
            )
            cdocs.append(
                service_monitor(
                    f"{chain.replace('_', '-')}-core",
                    CORE_NAMESPACE,
                    "rpc",
                    chain,
                    tier,
                )
            )
            core_total += count
        cpath = output_dir / f"core-{region}.yaml"
        cpath.write_text(
            "\n---\n".join(yaml.safe_dump(d, sort_keys=False) for d in cdocs),
            encoding="utf-8",
        )
        core_files.append(str(cpath))

    storage_totals: dict[str, int] = {}
    for entry in core_allocation.get("regions", []):
        region = entry["region"]
        storage_totals[region] = sum(
            storage_tib(chain, tier_map[chain]) * count
            for chain, count in entry.get("coreNodes", {}).items()
        )

    report = {
        "status": "BLOCKED" if blockers else "READY_FOR_GOVERNED_ROLLOUT",
        "mode": "RENDER_ONLY",
        "outputDirectory": str(output_dir),
        "declaredMainnets": len(catalogue_names),
        "tierSizes": {t: len(tiers["tiers"][t]["chains"]) for t in TIER_ORDER},
        "validatorReplicas": validator_total,
        "validatorReplicasByRegion": {
            r: validator_allocation["regions"][r]["replicas"] for r in CORE_REGIONS
        },
        "coreNodes": core_total,
        "coreNodesByRegion": {
            e["region"]: e["regionTotal"] for e in core_allocation.get("regions", [])
        },
        "coreStorageTiBByRegion": storage_totals,
        "tier1SigningPosture": "DISABLED_PENDING_MANDATORY_GATES",
        "gateReference": GATE_REFERENCE,
        "catalogueAdvisories": advisories,
        "manifests": validator_files + core_files,
        "blockers": sorted(set(blockers)),
    }
    (output_dir / "render-report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--client-id", required=True)
    parser.add_argument("--koreid", required=True)
    parser.add_argument("--acr-name", required=True)
    parser.add_argument("--validator-image", required=True)
    parser.add_argument("--core-image", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    if not CLIENT_ID_PATTERN.fullmatch(args.client_id):
        parser.error("--client-id must be a GUID")
    if not KOREID_PATTERN.fullmatch(args.koreid):
        parser.error("--koreid must match KID-<TYPE>-<DOMAIN>-<YYYYMMDD>-<HASH16>")
    if not re.fullmatch(r"[a-zA-Z0-9]{5,50}", args.acr_name):
        parser.error("--acr-name is invalid")
    for argument, repository in (
        (args.validator_image, "universal-validator"),
        (args.core_image, "universal-core"),
    ):
        match = IMAGE_REFERENCE_PATTERN.fullmatch(argument)
        if match is None or match.group("repository") != repository:
            parser.error(f"immutable ACR image reference is invalid: {repository}")
    return args


def main() -> int:
    report = render(parse_args())
    print(json.dumps(report, indent=2))
    return 2 if report["status"] == "BLOCKED" else 0


if __name__ == "__main__":
    sys.exit(main())
