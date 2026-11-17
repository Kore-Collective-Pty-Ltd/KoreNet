#!/usr/bin/env python3
"""Render and validate the governed universal node/validator release manifests."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parents[3]
ALLOCATION_PATH = (
    ROOT / "config/fleet/universal-validator-regional-allocation.omegafinal.json"
)
CATALOGUE_PATH = ROOT / "Infrastructure/blockchain/mainnets-110.yaml"
RUNTIME_CONFIG_PATH = ROOT / "config/fleet/universal-node-runtime.omegafinal.yaml"
CHAIN_SERVICES_PATH = ROOT / "config/fleet/universal-chain-services.omegafinal.yaml"
CENTRAL_TEMPLATE_PATH = (
    ROOT / "Infrastructure/blockchain/universal-node-mesh-omegafinal.template.yaml"
)
REGIONAL_TEMPLATE_PATH = (
    ROOT / "Infrastructure/blockchain/universal-validator-regional.template.yaml"
)
REGIONAL_CORE_ALLOCATION_PATH = (
    ROOT / "config/fleet/universal-core-regional-allocation.omegafinal.json"
)
REGIONAL_CORE_TEMPLATE_PATH = (
    ROOT / "Infrastructure/blockchain/universal-core-regional.template.yaml"
)
CLIENT_ID_PATTERN = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
)
KOREID_PATTERN = re.compile(r"^KID-[A-Z0-9]+-[A-Z0-9]+-[0-9]{8}-[A-F0-9]{16}$")
PLACEHOLDER_PATTERN = re.compile(r"__[A-Z0-9_]+__")
IMAGE_REFERENCE_PATTERN = re.compile(
    r"^(?P<registry>[a-z0-9][a-z0-9.-]*\.[a-z]{2,})/(?P<repository>universal-core|universal-node|universal-validator)@sha256:[a-f0-9]{64}$"
)
EXPECTED_VALIDATORS = 77
REQUESTED_MAINNETS = 110
# Catalogue entries normally carry no status; any declared status other than
# these means the endpoint is not yet verified and must block.
VERIFIED_MAINNET_STATUSES = frozenset({"VERIFIED", "READY"})
REQUIRED_NATIVE_SERVICES = {
    "bitcoin",
    "ethereum",
    "korechain",
    "binance_smart_chain",
    "polygon",
    "tron",
    "avalanche",
    "arbitrum_one",
}
EXPECTED_REGIONAL_CORE_GROUPS = 6
EXPECTED_REGIONAL_CORE_REPLICAS = 6
EXPECTED_REGIONAL_NODE_REPLICAS = 42


def azure_cli() -> str:
    configured = os.environ.get("AZURE_CLI")
    resolved = configured or shutil.which("az.cmd") or shutil.which("az")
    if not resolved:
        raise RuntimeError(
            "Azure CLI was not found; set AZURE_CLI to its executable path"
        )
    return resolved


def load_inputs() -> tuple[dict[str, Any], dict[str, Any], str, str, str]:
    allocation = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))
    catalogue_text = CATALOGUE_PATH.read_text(encoding="utf-8-sig")
    catalogue = yaml.safe_load(catalogue_text)
    central_template = CENTRAL_TEMPLATE_PATH.read_text(encoding="utf-8")
    regional_template = REGIONAL_TEMPLATE_PATH.read_text(encoding="utf-8")
    return allocation, catalogue, catalogue_text, central_template, regional_template


def load_runtime_config() -> dict[str, Any]:
    config = yaml.safe_load(RUNTIME_CONFIG_PATH.read_text(encoding="utf-8"))
    if (
        not isinstance(config, dict)
        or config.get("schema") != "korenet.universal-node-runtime/v1"
    ):
        raise ValueError("universal node runtime configuration schema is invalid")
    endpoints = config.get("endpoints")
    supersonic = config.get("supersonic")
    registry = config.get("registry")
    if (
        not isinstance(endpoints, dict)
        or not isinstance(supersonic, dict)
        or not isinstance(registry, dict)
    ):
        raise ValueError(
            "universal node runtime registry, endpoints, and Supersonic profiles are required"
        )
    if registry != {"environmentVariable": "ACR_NAME", "requireRemoteDigest": True}:
        raise ValueError("universal node runtime registry policy is invalid")
    required_endpoints = {
        "workflowEngine",
        "serviceBusNamespace",
        "eventHubNamespace",
        "eventGridTopic",
        "dependencyHealth",
        "korechain",
        "vectorMesh",
    }
    if set(endpoints) != required_endpoints or any(
        not str(value).strip() for value in endpoints.values()
    ):
        raise ValueError("universal node runtime endpoint configuration is incomplete")
    for name in ("universalCore", "universalNode", "universalValidator"):
        profile = supersonic.get(name)
        if not isinstance(profile, dict) or set(profile) != {
            "profile",
            "parallelism",
            "cacheMiB",
        }:
            raise ValueError(f"Supersonic profile is incomplete: {name}")
        if int(profile["parallelism"]) < 1 or int(profile["cacheMiB"]) < 512:
            raise ValueError(f"Supersonic profile is undersized: {name}")
    return config


def validate_chain_services() -> tuple[list[dict[str, Any]], list[str]]:
    catalogue = yaml.safe_load(CHAIN_SERVICES_PATH.read_text(encoding="utf-8"))
    if (
        not isinstance(catalogue, dict)
        or catalogue.get("schema") != "korenet.universal-chain-services/v1"
    ):
        return [], ["universal chain service catalogue schema is invalid"]
    if catalogue.get("mode") != "FAIL_CLOSED":
        return [], ["universal chain service catalogue must be fail-closed"]
    services = catalogue.get("services")
    if not isinstance(services, list):
        return [], ["universal chain service catalogue has no services"]
    names = [service.get("chain") for service in services if isinstance(service, dict)]
    blockers: list[str] = []
    if len(names) != len(set(names)):
        blockers.append("universal chain service catalogue contains duplicate chains")
    missing = REQUIRED_NATIVE_SERVICES.difference(names)
    if missing:
        blockers.append(
            f"universal chain service catalogue is missing: {', '.join(sorted(missing))}"
        )
    for service in services:
        if not isinstance(service, dict):
            blockers.append(
                "universal chain service catalogue contains an invalid record"
            )
            continue
        chain = service.get("chain")
        status = service.get("status")
        if status != "READY":
            detail = service.get("blocker") or "blocker detail is missing"
            blockers.append(f"chain service {chain} is not ready: {status} ({detail})")
            continue
        if not service.get("implementationPath") or not service.get("serviceName"):
            blockers.append(
                f"chain service {chain} claims READY without implementation and service identity"
            )
    return services, blockers


def validate_inputs(allocation: dict[str, Any], catalogue: dict[str, Any]) -> list[str]:
    blockers: list[str] = []
    regions = allocation.get("regions", [])
    replica_total = sum(int(region.get("replicas", 0)) for region in regions)
    unique_regions = {region.get("region") for region in regions}
    unique_clusters = {region.get("cluster") for region in regions}
    if replica_total != EXPECTED_VALIDATORS:
        blockers.append(
            f"validator allocation is {replica_total}, expected {EXPECTED_VALIDATORS}"
        )
    if len(unique_regions) != len(regions) or len(unique_clusters) != len(regions):
        blockers.append("regional allocation contains duplicate regions or clusters")
    if allocation.get("eligibleRegionCount") != len(regions):
        blockers.append("eligibleRegionCount does not match the regional allocation")

    mainnets = catalogue.get("mainnets", []) if isinstance(catalogue, dict) else []
    if len(mainnets) != REQUESTED_MAINNETS:
        blockers.append(
            f"mainnet catalogue contains {len(mainnets)} records, requested target is {REQUESTED_MAINNETS}"
        )
    names = [entry.get("name") for entry in mainnets]
    if len(set(names)) != len(names):
        blockers.append("mainnet catalogue contains duplicate names")
    for entry in mainnets:
        endpoint = entry.get("rpc_url")
        status = entry.get("status")
        if not endpoint:
            blockers.append(
                f"mainnet {entry.get('name')} has no verified RPC endpoint ({status or 'status missing'})"
            )
        elif status and status not in VERIFIED_MAINNET_STATUSES:
            # A declared endpoint whose status marks it unverified (e.g. an adapter
            # that is not built yet) must block exactly like a missing endpoint.
            blockers.append(
                f"mainnet {entry.get('name')} has no verified RPC endpoint ({status})"
            )
        elif "example.com" in str(endpoint).lower():
            blockers.append(
                f"mainnet {entry.get('name')} uses a placeholder RPC endpoint"
            )
        else:
            host = urlparse(str(endpoint)).hostname or ""
            if host and "." not in host and host not in {"localhost"}:
                blockers.append(
                    f"mainnet {entry.get('name')} uses cluster-local endpoint {host}; "
                    "a per-region adapter or globally resolvable endpoint is required"
                )
    return blockers


def load_regional_core_inputs() -> tuple[dict[str, Any], str]:
    allocation = json.loads(REGIONAL_CORE_ALLOCATION_PATH.read_text(encoding="utf-8"))
    template = REGIONAL_CORE_TEMPLATE_PATH.read_text(encoding="utf-8")
    return allocation, template


def validate_regional_core_allocation(allocation: dict[str, Any]) -> list[str]:
    blockers: list[str] = []
    regions = allocation.get("regions", [])
    core_replicas = len(regions) * int(allocation.get("coreReplicasPerRegion", 0))
    node_replicas = len(regions) * int(
        allocation.get("universalNodeReplicasPerRegion", 0)
    )
    if len(regions) != EXPECTED_REGIONAL_CORE_GROUPS:
        blockers.append(
            f"regional core allocation contains {len(regions)} groups, expected {EXPECTED_REGIONAL_CORE_GROUPS}"
        )
    if core_replicas != EXPECTED_REGIONAL_CORE_REPLICAS:
        blockers.append(
            f"regional core replica total is {core_replicas}, expected {EXPECTED_REGIONAL_CORE_REPLICAS}"
        )
    if node_replicas != EXPECTED_REGIONAL_NODE_REPLICAS:
        blockers.append(
            f"regional universal node total is {node_replicas}, expected {EXPECTED_REGIONAL_NODE_REPLICAS}"
        )
    if len({entry.get("region") for entry in regions}) != len(regions):
        blockers.append("regional core allocation contains duplicate regions")
    if len({entry.get("cluster") for entry in regions}) != len(regions):
        blockers.append("regional core allocation contains duplicate clusters")
    for entry in regions:
        if not entry.get("workloadIdentityEnabled") or not entry.get("oidcIssuer"):
            blockers.append(
                f"regional core target {entry.get('cluster')} lacks measured Workload Identity"
            )
        if not entry.get("premiumZrsFileStorage"):
            blockers.append(
                f"regional core target {entry.get('region')} lacks Premium ZRS FileStorage"
            )
        if entry.get("networkPolicy") in (None, "none"):
            blockers.append(
                f"regional core target {entry.get('cluster')} has no enforced network policy"
            )
        if not entry.get("requiresDedicatedPool"):
            required = allocation.get("resourceRequestsPerGroup", {})
            if float(entry.get("observedFreeCpu", 0)) < float(required.get("cpu", 0)):
                blockers.append(
                    f"regional core target {entry.get('cluster')} lacks measured CPU headroom"
                )
            if float(entry.get("observedFreeMemoryGi", 0)) < float(
                required.get("memoryGi", 0)
            ):
                blockers.append(
                    f"regional core target {entry.get('cluster')} lacks measured memory headroom"
                )
    return blockers


def replace_tokens(template: str, values: dict[str, str]) -> str:
    rendered = template
    for key, value in values.items():
        rendered = rendered.replace(f"__{key}__", value)
    unresolved = sorted(set(PLACEHOLDER_PATTERN.findall(rendered)))
    if unresolved:
        raise ValueError(f"unresolved template placeholders: {', '.join(unresolved)}")
    return rendered


def catalogue_configmap(namespace: str, catalogue_text: str) -> str:
    document = {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {
            "name": "universal-mainnet-catalog",
            "namespace": namespace,
            "labels": {"app.kubernetes.io/part-of": "universal-node-mesh"},
        },
        "data": {"mainnets-110.yaml": catalogue_text},
    }
    return yaml.safe_dump(document, sort_keys=False).rstrip()


def validate_yaml(text: str, source: str) -> None:
    documents = list(yaml.safe_load_all(text))
    if not documents or any(document is None for document in documents):
        raise ValueError(f"{source} contains an empty YAML document")
    for document in documents:
        if (
            not isinstance(document, dict)
            or "apiVersion" not in document
            or "kind" not in document
        ):
            raise ValueError(f"{source} contains a non-Kubernetes document")


def discover_live_clusters() -> dict[str, dict[str, Any]]:
    result = subprocess.run(
        [azure_cli(), "aks", "list", "--output", "json"],
        check=True,
        capture_output=True,
        text=True,
    )
    clusters = json.loads(result.stdout)
    return {
        cluster["name"]: {
            "region": cluster["location"],
            "resourceGroup": cluster["resourceGroup"],
            "provisioningState": cluster["provisioningState"],
            "powerState": (cluster.get("powerState") or {}).get("code", "Unknown"),
            "oidcEnabled": bool(
                (cluster.get("oidcIssuerProfile") or {}).get("enabled")
            ),
            "workloadIdentityEnabled": bool(
                (
                    (cluster.get("securityProfile") or {}).get("workloadIdentity") or {}
                ).get("enabled")
            ),
            "issuerUrl": (cluster.get("oidcIssuerProfile") or {}).get("issuerUrl"),
        }
        for cluster in clusters
    }


def validate_live_allocation(
    allocation: dict[str, Any], live: dict[str, dict[str, Any]] | None = None
) -> list[str]:
    blockers: list[str] = []
    live = live or discover_live_clusters()
    for target in allocation["regions"]:
        observed = live.get(target["cluster"])
        if observed is None:
            blockers.append(f"cluster {target['cluster']} does not exist")
            continue
        if (
            observed["region"] != target["region"]
            or observed["resourceGroup"] != target["resourceGroup"]
        ):
            blockers.append(f"cluster {target['cluster']} metadata drifted: {observed}")
        if (
            observed["provisioningState"] != "Succeeded"
            or observed["powerState"] != "Running"
        ):
            blockers.append(f"cluster {target['cluster']} is not healthy: {observed}")
        if not observed["oidcEnabled"] or not observed["workloadIdentityEnabled"]:
            blockers.append(
                f"cluster {target['cluster']} lacks OIDC/Workload Identity: "
                f"oidc={observed['oidcEnabled']}, workloadIdentity={observed['workloadIdentityEnabled']}"
            )
    return blockers


def validate_live_regional_cores(
    allocation: dict[str, Any], live: dict[str, dict[str, Any]]
) -> list[str]:
    blockers: list[str] = []
    for target in allocation["regions"]:
        observed = live.get(target["cluster"])
        if observed is None:
            blockers.append(f"regional core cluster {target['cluster']} does not exist")
            continue
        if (
            observed["region"] != target["region"]
            or observed["resourceGroup"] != target["resourceGroup"]
        ):
            blockers.append(
                f"regional core cluster {target['cluster']} metadata drifted: {observed}"
            )
        if (
            observed["provisioningState"] != "Succeeded"
            or observed["powerState"] != "Running"
        ):
            blockers.append(
                f"regional core cluster {target['cluster']} is not healthy: {observed}"
            )
        if not observed["oidcEnabled"] or not observed["workloadIdentityEnabled"]:
            blockers.append(
                f"regional core cluster {target['cluster']} lacks live OIDC/Workload Identity"
            )
        if target.get("requiresDedicatedPool"):
            pool_name = target["dedicatedPool"]["name"]
            result = subprocess.run(
                [
                    azure_cli(),
                    "aks",
                    "nodepool",
                    "list",
                    "--resource-group",
                    target["resourceGroup"],
                    "--cluster-name",
                    target["cluster"],
                    "--output",
                    "json",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            pools = json.loads(result.stdout)
            if not any(
                pool.get("name") == pool_name
                and pool.get("provisioningState") == "Succeeded"
                for pool in pools
            ):
                blockers.append(
                    f"regional core cluster {target['cluster']} is missing dedicated pool {pool_name}"
                )
    return blockers


def validate_live_images(
    acr_name: str, image_references: tuple[str, str, str]
) -> list[str]:
    blockers: list[str] = []
    registry_result = subprocess.run(
        [
            azure_cli(),
            "acr",
            "show",
            "--name",
            acr_name,
            "--query",
            "loginServer",
            "--output",
            "tsv",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    login_server = registry_result.stdout.strip()
    if registry_result.returncode != 0 or not login_server:
        return [f"ACR login server is unavailable: {acr_name}"]
    for reference in image_references:
        registry_and_repository, digest = reference.rsplit("@", 1)
        registry, repository = registry_and_repository.split("/", 1)
        if registry != login_server:
            blockers.append(f"ACR image registry does not match {acr_name}: {registry}")
            continue
        result = subprocess.run(
            [
                azure_cli(),
                "acr",
                "manifest",
                "show-metadata",
                "--registry",
                acr_name,
                "--name",
                f"{repository}@{digest}",
                "--query",
                "digest",
                "--output",
                "tsv",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0 or result.stdout.strip() != digest:
            blockers.append(f"ACR image digest is unavailable: {repository}@{digest}")
    return blockers


def render(args: argparse.Namespace) -> dict[str, Any]:
    allocation, catalogue, catalogue_text, central_template, regional_template = (
        load_inputs()
    )
    regional_core_allocation, regional_core_template = load_regional_core_inputs()
    runtime_config = load_runtime_config()
    chain_services, chain_service_blockers = validate_chain_services()
    blockers = validate_inputs(allocation, catalogue)
    blockers.extend(chain_service_blockers)
    blockers.extend(validate_regional_core_allocation(regional_core_allocation))
    live_clusters: dict[str, dict[str, Any]] | None = None
    if args.live_discovery:
        live_clusters = discover_live_clusters()
        blockers.extend(validate_live_allocation(allocation, live_clusters))
        blockers.extend(
            validate_live_regional_cores(regional_core_allocation, live_clusters)
        )
        blockers.extend(
            validate_live_images(
                args.acr_name, (args.core_image, args.node_image, args.validator_image)
            )
        )

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    endpoints = runtime_config["endpoints"]
    supersonic = runtime_config["supersonic"]
    common = {
        "UNIVERSAL_NODE_CLIENT_ID": args.client_id,
        "UNIVERSAL_NODE_KOREID": args.koreid,
        "UNIVERSAL_CORE_IMAGE": args.core_image,
        "UNIVERSAL_NODE_IMAGE": args.node_image,
        "UNIVERSAL_VALIDATOR_IMAGE": args.validator_image,
        "WORKFLOW_ENGINE_ENDPOINT": str(endpoints["workflowEngine"]),
        "SERVICE_BUS_NAMESPACE_FQDN": str(endpoints["serviceBusNamespace"]),
        "EVENT_HUB_NAMESPACE_FQDN": str(endpoints["eventHubNamespace"]),
        "EVENTGRID_TOPIC_ENDPOINT": str(endpoints["eventGridTopic"]),
        "DEPENDENCY_HEALTH_ENDPOINTS": str(endpoints["dependencyHealth"]),
        "KORECHAIN_ENDPOINT": str(endpoints["korechain"]),
        "VECTORMESH_ENDPOINT": str(endpoints["vectorMesh"]),
        "CORE_SUPERSONIC_PROFILE": str(supersonic["universalCore"]["profile"]),
        "CORE_SUPERSONIC_PARALLELISM": str(supersonic["universalCore"]["parallelism"]),
        "CORE_SUPERSONIC_CACHE_MIB": str(supersonic["universalCore"]["cacheMiB"]),
        "NODE_SUPERSONIC_PROFILE": str(supersonic["universalNode"]["profile"]),
        "NODE_SUPERSONIC_PARALLELISM": str(supersonic["universalNode"]["parallelism"]),
        "NODE_SUPERSONIC_CACHE_MIB": str(supersonic["universalNode"]["cacheMiB"]),
        "VALIDATOR_SUPERSONIC_PROFILE": str(
            supersonic["universalValidator"]["profile"]
        ),
        "VALIDATOR_SUPERSONIC_PARALLELISM": str(
            supersonic["universalValidator"]["parallelism"]
        ),
        "VALIDATOR_SUPERSONIC_CACHE_MIB": str(
            supersonic["universalValidator"]["cacheMiB"]
        ),
    }
    central = replace_tokens(central_template, common)
    central = "\n---\n".join(
        [
            catalogue_configmap("universal-core", catalogue_text),
            catalogue_configmap("universal-nodes", catalogue_text),
            central,
        ]
    )
    validate_yaml(central, "central manifest")
    (output_dir / "universal-node-mesh.yaml").write_text(central, encoding="utf-8")

    rendered_regions: list[dict[str, Any]] = []
    for target in allocation["regions"]:
        values = common | {
            "REGION": target["region"],
            "CLUSTER": target["cluster"],
            "REPLICAS": str(target["replicas"]),
            "MIN_AVAILABLE": str(max(1, int(target["replicas"]) - 1)),
        }
        manifest = replace_tokens(regional_template, values)
        manifest = "\n---\n".join(
            [catalogue_configmap("universal-validators", catalogue_text), manifest]
        )
        validate_yaml(manifest, target["cluster"])
        path = output_dir / f"universal-validator-{target['region']}.yaml"
        path.write_text(manifest, encoding="utf-8")
        rendered_regions.append(target)

    rendered_core_groups: list[dict[str, Any]] = []
    for target in regional_core_allocation["regions"]:
        if target.get("requiresDedicatedPool"):
            scheduling_constraints = "\n".join(
                [
                    "nodeSelector:",
                    "        korenet.cloud/workload: universal-core",
                    "      tolerations:",
                    "        - key: korenet.cloud/workload",
                    "          operator: Equal",
                    "          value: universal-core",
                    "          effect: NoSchedule",
                ]
            )
        else:
            scheduling_constraints = "nodeSelector: {}"
        values = common | {
            "REGION": target["region"],
            "CLUSTER": target["cluster"],
            "SCHEDULING_CONSTRAINTS": scheduling_constraints,
        }
        manifest = replace_tokens(regional_core_template, values)
        manifest = "\n---\n".join(
            [catalogue_configmap("universal-core-mesh", catalogue_text), manifest]
        )
        validate_yaml(manifest, f"regional core {target['cluster']}")
        path = output_dir / f"universal-core-group-{target['region']}.yaml"
        path.write_text(manifest, encoding="utf-8")
        rendered_core_groups.append(target)

    report = {
        "status": "BLOCKED" if blockers else "READY_FOR_GOVERNED_ROLLOUT",
        "mode": "RENDER_ONLY",
        "outputDirectory": str(output_dir),
        "validatorReplicas": sum(item["replicas"] for item in rendered_regions),
        "regionalClusters": len(rendered_regions),
        "declaredMainnets": len(catalogue.get("mainnets", [])),
        "requestedMainnets": REQUESTED_MAINNETS,
        "nativeChainServices": len(chain_services),
        "readyNativeChainServices": sum(
            service.get("status") == "READY" for service in chain_services
        ),
        "regionalCoreGroups": len(rendered_core_groups),
        "regionalCoreReplicas": len(rendered_core_groups),
        "regionalUniversalNodeReplicas": len(rendered_core_groups) * 7,
        "regionalStorageTiB": len(rendered_core_groups) * 32,
        "blockers": sorted(set(blockers)),
    }
    (output_dir / "render-report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    if live_clusters is not None:
        bindings: list[dict[str, str]] = []
        for target in allocation["regions"]:
            observed = live_clusters.get(target["cluster"], {})
            issuer = observed.get("issuerUrl")
            if issuer:
                bindings.append(
                    {
                        "issuer": issuer,
                        "namespace": "universal-validators",
                        "serviceAccount": "universal-validator",
                        "cluster": target["cluster"],
                    }
                )
        for target in regional_core_allocation["regions"]:
            bindings.append(
                {
                    "issuer": target["oidcIssuer"],
                    "namespace": "universal-core-mesh",
                    "serviceAccount": "universal-node",
                    "cluster": target["cluster"],
                }
            )
        eastus = next(
            target for target in allocation["regions"] if target["region"] == "eastus"
        )
        eastus_issuer = live_clusters.get(eastus["cluster"], {}).get("issuerUrl")
        if eastus_issuer:
            for namespace in ("universal-core", "universal-nodes"):
                bindings.append(
                    {
                        "issuer": eastus_issuer,
                        "namespace": namespace,
                        "serviceAccount": "universal-node",
                        "cluster": eastus["cluster"],
                    }
                )
        (output_dir / "federated-bindings.json").write_text(
            json.dumps(bindings, indent=2) + "\n", encoding="utf-8"
        )
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--client-id", required=True)
    parser.add_argument("--koreid", required=True)
    parser.add_argument("--acr-name", required=True)
    parser.add_argument("--core-image", required=True)
    parser.add_argument("--node-image", required=True)
    parser.add_argument("--validator-image", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--live-discovery", action="store_true")
    parser.add_argument(
        "--tiered",
        action="store_true",
        help="also render the per-chain tiered fleet (430 validators / 480 core nodes)",
    )
    args = parser.parse_args()
    if not CLIENT_ID_PATTERN.fullmatch(args.client_id):
        parser.error("--client-id must be a GUID")
    if not KOREID_PATTERN.fullmatch(args.koreid):
        parser.error("--koreid must match KID-<TYPE>-<DOMAIN>-<YYYYMMDD>-<HASH16>")
    if not re.fullmatch(r"[a-zA-Z0-9]{5,50}", args.acr_name):
        parser.error("--acr-name is invalid")
    expected_repositories = ("universal-core", "universal-node", "universal-validator")
    registries: set[str] = set()
    for argument, repository in zip(
        (args.core_image, args.node_image, args.validator_image),
        expected_repositories,
        strict=True,
    ):
        match = IMAGE_REFERENCE_PATTERN.fullmatch(argument)
        if match is None or match.group("repository") != repository:
            parser.error(f"immutable ACR image reference is invalid: {repository}")
        registries.add(match.group("registry"))
    if len(registries) != 1:
        parser.error("all immutable image references must use the same registry")
    return args


def main() -> int:
    args = parse_args()
    report = render(args)
    if args.tiered:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from render_tiered_fleet import render as render_tiered

        tiered_report = render_tiered(args)
        report["tieredFleet"] = tiered_report
        if tiered_report["status"] == "BLOCKED":
            report["status"] = "BLOCKED"
        (args.output_dir.resolve() / "render-report.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(report, indent=2))
    return 2 if report["status"] == "BLOCKED" else 0


if __name__ == "__main__":
    sys.exit(main())
