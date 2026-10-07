#!/usr/bin/env python3
"""Collect an evidence-hashed OmegaFinal software/cloud inventory from AKS."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "korenet.omegafinal-observed-software-inventory/v1"
WORKLOAD_KINDS = ("deployment", "statefulset", "daemonset", "cronjob", "job")


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha256(value: object) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _kubectl(context: str, *args: str) -> dict[str, Any]:
    result = subprocess.run(
        ["kubectl", "--context", context, *args, "-o", "json", "--request-timeout=30s"],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout).strip()[-2000:])
    payload = json.loads(result.stdout)
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise RuntimeError(f"kubectl {' '.join(args)} returned an invalid list")
    return payload


def build_inventory(
    *,
    context: str,
    captured_at_utc: str,
    workloads_payload: dict[str, Any],
    ingresses_payload: dict[str, Any],
    nodes_payload: dict[str, Any],
    pods_payload: dict[str, Any] | None = None,
    network_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    workloads: list[dict[str, Any]] = []
    images: set[str] = set()
    namespaces: set[str] = set()
    for item in workloads_payload["items"]:
        metadata = item.get("metadata") or {}
        spec = item.get("spec") or {}
        status = item.get("status") or {}
        kind = str(item.get("kind") or "")
        template_spec = (
            (spec.get("jobTemplate") or {}).get("spec", {})
            if kind == "CronJob"
            else spec
        )
        template = (template_spec.get("template") or {}).get("spec") or {}
        containers = (template.get("containers") or []) + (
            template.get("initContainers") or []
        )
        record_images = sorted(
            str(container.get("image"))
            for container in containers
            if container.get("image")
        )
        images.update(record_images)
        namespace = str(metadata.get("namespace") or "default")
        namespaces.add(namespace)
        workloads.append(
            {
                "kind": kind,
                "namespace": namespace,
                "name": str(metadata.get("name") or ""),
                "selector": spec.get("selector"),
                "images": record_images,
                "containers": [
                    {
                        "name": container.get("name"),
                        "image": container.get("image"),
                        "role": role,
                    }
                    for field, role in (
                        ("containers", "application"),
                        ("initContainers", "init"),
                    )
                    for container in template.get(field) or []
                ],
                # Kubernetes semantics: absent spec.replicas defaults to 1
                # for Deployment/StatefulSet, not 0 — null would wrongly
                # exclude healthy 1/1 workloads from readiness checks.
                "desiredReplicas": spec.get(
                    "replicas",
                    status.get("desiredNumberScheduled",
                               1 if kind in ("Deployment", "StatefulSet")
                               else None),
                ),
                "suspended": spec.get("suspend"),
                "schedule": spec.get("schedule"),
                "generation": metadata.get("generation"),
                "owners": metadata.get("ownerReferences") or [],
                "gitOpsTrackingId": (metadata.get("annotations") or {}).get(
                    "argocd.argoproj.io/tracking-id"
                ),
                "conditions": [
                    {key: condition.get(key) for key in ("type", "status", "reason")}
                    for condition in status.get("conditions") or []
                ],
                "readyReplicas": status.get("numberReady", status.get("readyReplicas")),
                "updatedReplicas": status.get(
                    "updatedNumberScheduled", status.get("updatedReplicas")
                ),
                "currentRevision": status.get("currentRevision"),
                "updateRevision": status.get("updateRevision"),
                "availableReplicas": status.get(
                    "numberAvailable", status.get("availableReplicas")
                ),
                "observedGeneration": status.get("observedGeneration"),
            }
        )
    workloads.sort(key=lambda row: (row["namespace"], row["kind"], row["name"]))

    ingresses: list[dict[str, Any]] = []
    for item in ingresses_payload["items"]:
        metadata = item.get("metadata") or {}
        spec = item.get("spec") or {}
        namespace = str(metadata.get("namespace") or "default")
        namespaces.add(namespace)
        routes = []
        for rule in spec.get("rules") or []:
            host = str(rule.get("host") or "")
            for path in (rule.get("http") or {}).get("paths") or []:
                backend = path.get("backend") or {}
                service = backend.get("service") or {}
                service_port = service.get("port") or {}
                routes.append(
                    {
                        "host": host,
                        "path": str(path.get("path") or "/"),
                        "pathType": path.get("pathType"),
                        "service": service.get("name"),
                        "port": service_port.get("number", service_port.get("name")),
                    }
                )
        routes.sort(key=lambda row: (row["host"], row["path"], str(row["service"])))
        ingresses.append(
            {
                "namespace": namespace,
                "name": str(metadata.get("name") or ""),
                "className": spec.get("ingressClassName"),
                "hosts": sorted(
                    str(rule.get("host"))
                    for rule in spec.get("rules") or []
                    if rule.get("host")
                ),
                "tlsHosts": sorted(
                    {
                        str(host)
                        for tls in spec.get("tls") or []
                        for host in tls.get("hosts") or []
                    }
                ),
                "routes": routes,
            }
        )
    ingresses.sort(key=lambda row: (row["namespace"], row["name"]))

    cloud_nodes: list[dict[str, Any]] = []
    for item in nodes_payload["items"]:
        metadata = item.get("metadata") or {}
        labels = metadata.get("labels") or {}
        status = item.get("status") or {}
        info = status.get("nodeInfo") or {}
        conditions = status.get("conditions") or []
        ready = next(
            (
                condition.get("status") == "True"
                for condition in conditions
                if condition.get("type") == "Ready"
            ),
            False,
        )
        cloud_nodes.append(
            {
                "name": str(metadata.get("name") or ""),
                "agentPool": labels.get("agentpool")
                or labels.get("kubernetes.azure.com/agentpool"),
                "region": labels.get("topology.kubernetes.io/region"),
                "zone": labels.get("topology.kubernetes.io/zone"),
                "instanceType": labels.get("node.kubernetes.io/instance-type"),
                "operatingSystem": info.get("operatingSystem"),
                "osImage": info.get("osImage"),
                "architecture": info.get("architecture"),
                "kubeletVersion": info.get("kubeletVersion"),
                "ready": ready,
                "classification": "LOGICAL_CLOUD_NODE_NOT_PHYSICAL_ASSET_EVIDENCE",
            }
        )
    cloud_nodes.sort(key=lambda row: row["name"])

    sections = {
        "workloads": workloads,
        "images": sorted(images),
        "ingresses": ingresses,
        "cloudNodes": cloud_nodes,
    }
    if pods_payload is not None:
        pods = []
        for item in pods_payload["items"]:
            metadata = item.get("metadata") or {}
            spec = item.get("spec") or {}
            status = item.get("status") or {}
            namespace = metadata.get("namespace") or "default"
            namespaces.add(namespace)
            containers = []
            for field, status_field, role in (
                ("containers", "containerStatuses", "application"),
                ("initContainers", "initContainerStatuses", "init"),
                ("ephemeralContainers", "ephemeralContainerStatuses", "ephemeral"),
            ):
                states = {
                    state["name"]: state for state in status.get(status_field) or []
                }
                for container in spec.get(field) or []:
                    state = states.get(container["name"], {})
                    current = state.get("state") or {}
                    containers.append(
                        {
                            "name": container["name"],
                            "role": role,
                            "declaredImage": container.get("image"),
                            "reportedImage": state.get("image"),
                            "imageId": state.get("imageID"),
                            "ready": state.get("ready"),
                            "restartCount": state.get("restartCount"),
                            "state": next(iter(current), None),
                            "reason": next(
                                (value.get("reason") for value in current.values()),
                                None,
                            ),
                        }
                    )
            pods.append(
                {
                    "namespace": namespace,
                    "name": metadata.get("name"),
                    "labels": metadata.get("labels") or {},
                    "owners": metadata.get("ownerReferences") or [],
                    "node": spec.get("nodeName"),
                    "phase": status.get("phase"),
                    "deleting": bool(metadata.get("deletionTimestamp")),
                    "containers": containers,
                }
            )
        sections["pods"] = sorted(pods, key=lambda row: (row["namespace"], row["name"]))
    if network_payload is not None:
        network = []
        for item in network_payload["items"]:
            metadata = item.get("metadata") or {}
            spec = item.get("spec") or {}
            namespace = metadata.get("namespace") or "default"
            namespaces.add(namespace)
            network.append(
                {
                    "kind": item.get("kind"),
                    "namespace": namespace,
                    "name": metadata.get("name"),
                    "service": (metadata.get("labels") or {}).get(
                        "kubernetes.io/service-name"
                    ),
                    "type": spec.get("type"),
                    "externalName": spec.get("externalName"),
                    "selector": spec.get("selector"),
                    "ports": spec.get("ports", item.get("ports")),
                    "endpoints": [
                        {
                            "ready": (endpoint.get("conditions") or {}).get("ready"),
                            "target": endpoint.get("targetRef"),
                            "node": endpoint.get("nodeName"),
                        }
                        for endpoint in item.get("endpoints") or []
                    ],
                }
            )
        sections["network"] = sorted(
            network, key=lambda row: (row["namespace"], row["kind"], row["name"])
        )
    evidence_hashes = {name: _sha256(records) for name, records in sections.items()}
    inventory = {
        "schema": SCHEMA,
        "capturedAtUtc": captured_at_utc,
        "source": {
            "type": "KUBERNETES_API_READ",
            "context": context,
            "commands": [
                "kubectl get deployment,statefulset,daemonset,cronjob,job -A -o json",
                "kubectl get ingress -A -o json",
                "kubectl get node -o json",
            ],
            "readOnly": True,
        },
        "status": "OBSERVED_LIVE",
        "scope": "SOFTWARE_AND_LOGICAL_CLOUD_INFRASTRUCTURE_ONLY",
        "counts": {
            "workloads": len(workloads),
            "images": len(images),
            "ingresses": len(ingresses),
            "cloudNodes": len(cloud_nodes),
            "namespaces": len(namespaces),
        },
        "evidenceHashes": evidence_hashes,
        **sections,
    }
    if pods_payload is not None:
        inventory["source"]["commands"].append("kubectl get pods -A -o json")
        inventory["counts"]["pods"] = len(sections["pods"])
    if network_payload is not None:
        inventory["source"]["commands"].append(
            "kubectl get services,endpointslices -A -o json"
        )
        inventory["counts"]["networkResources"] = len(sections["network"])
    inventory["payloadSha256"] = _sha256(inventory)
    return inventory


def collect(context: str, captured_at_utc: str) -> dict[str, Any]:
    return build_inventory(
        context=context,
        captured_at_utc=captured_at_utc,
        workloads_payload=_kubectl(context, "get", ",".join(WORKLOAD_KINDS), "-A"),
        ingresses_payload=_kubectl(context, "get", "ingress", "-A"),
        nodes_payload=_kubectl(context, "get", "node"),
        pods_payload=_kubectl(context, "get", "pods", "-A"),
        network_payload=_kubectl(context, "get", "services,endpointslices", "-A"),
    )


def unique_contexts(config: dict[str, Any]) -> list[str]:
    servers = {
        entry["name"]: entry["cluster"]["server"]
        for entry in config.get("clusters", [])
    }
    selected: dict[str, str] = {}
    for entry in sorted(
        config.get("contexts", []),
        key=lambda entry: (
            entry["name"].endswith("-admin"),
            entry["name"].startswith("sa-probe-"),
            entry["name"],
        ),
    ):
        server = servers[entry["context"]["cluster"]]
        selected.setdefault(server, entry["name"])
    return sorted(selected.values())


def collect_fleet(
    contexts: list[str],
    output: Path,
    passes: int,
    workers: int,
    resume: bool = False,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    if not contexts or len(contexts) != len(set(contexts)):
        raise ValueError("A nonempty unique context list is required")
    if not 1 <= passes <= 5 or not 1 <= workers <= 8:
        raise ValueError("passes must be 1..5 and workers 1..8")
    output.mkdir(parents=True, exist_ok=resume)
    correlation_id = (
        str(uuid.UUID(correlation_id)) if correlation_id else str(uuid.uuid4())
    )
    report: dict[str, Any] = {
        "schema": "korenet.omegafinal-fleet-inventory/v1",
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "eventType": "fleet.inventory.collected",
        "mode": "OMEGA_FULL",
        "readOnly": True,
        "contexts": contexts,
        "passes": [],
        "deploymentStatus": "NOT_EXECUTED",
        "integrationStatus": "NOT_VERIFIED",
        "registryCurrencyStatus": "NOT_VERIFIED",
    }
    summary_path = output / "summary.json"
    previous_passes = {}
    if resume and summary_path.exists():
        previous = json.loads(summary_path.read_text(encoding="utf-8"))
        if previous["contexts"] != contexts:
            raise ValueError("Cannot resume with a different cluster inventory")
        correlation_id = previous["correlationId"]
        report["correlationId"] = correlation_id
        report["causationId"] = correlation_id
        previous_passes = {entry["pass"]: entry for entry in previous["passes"]}
    for pass_number in range(1, passes + 1):
        pass_dir = output / f"pass-{pass_number:02d}"
        pass_dir.mkdir(exist_ok=resume)
        prior_pass = previous_passes.get(pass_number, {})
        started = prior_pass.get("startedAtUtc", datetime.now(timezone.utc).isoformat())
        results = []
        checkpoint = pass_dir / "results.json"
        if resume and checkpoint.exists():
            results = json.loads(checkpoint.read_text(encoding="utf-8"))
        completed = {result["context"] for result in results}
        for context in contexts:
            filename = f"cluster-{contexts.index(context):03d}.json"
            saved_path = pass_dir / filename
            if resume and saved_path.exists():
                saved = json.loads(saved_path.read_text(encoding="utf-8"))
                claimed_hash = saved.pop("payloadSha256")
                if (
                    saved["source"]["context"] != context
                    or _sha256(saved) != claimed_hash
                ):
                    raise ValueError(
                        "Saved cluster evidence failed integrity verification"
                    )
                started = min(started, saved["capturedAtUtc"])
                if context not in completed:
                    results.append(
                        {
                            "context": context,
                            "status": "OBSERVED",
                            "counts": saved["counts"],
                            "payloadSha256": claimed_hash,
                            "file": f"{pass_dir.name}/{filename}",
                        }
                    )
                    completed.add(context)
            elif (
                context in completed
                and next(result for result in results if result["context"] == context)[
                    "status"
                ]
                == "OBSERVED"
            ):
                raise ValueError("Saved cluster evidence is missing")
        with ThreadPoolExecutor(max_workers=workers) as pool:
            tasks = {
                pool.submit(collect, context, started): context
                for context in contexts
                if context not in completed
            }
            for task in as_completed(tasks):
                context = tasks[task]
                try:
                    inventory = task.result()
                except Exception as error:
                    result = {
                        "context": context,
                        "status": "UNKNOWN",
                        "errorType": type(error).__name__,
                    }
                else:
                    filename = f"cluster-{contexts.index(context):03d}.json"
                    (pass_dir / filename).write_text(
                        json.dumps(inventory, indent=2) + "\n", encoding="utf-8"
                    )
                    result = {
                        "context": context,
                        "status": "OBSERVED",
                        "counts": inventory["counts"],
                        "payloadSha256": inventory["payloadSha256"],
                        "file": f"{pass_dir.name}/{filename}",
                    }
                results.append(result)
                temporary = checkpoint.with_suffix(".tmp")
                temporary.write_text(
                    json.dumps(results, indent=2) + "\n", encoding="utf-8"
                )
                temporary.replace(checkpoint)
                print(
                    json.dumps(
                        {
                            "correlationId": correlation_id,
                            "causationId": correlation_id,
                            "timestampUtc": datetime.now(timezone.utc).isoformat(),
                            "severity": (
                                "ERROR" if result["status"] == "UNKNOWN" else "INFO"
                            ),
                            "source": "omegafinal-software-inventory",
                            "eventType": "fleet.inventory.cluster",
                            "pass": pass_number,
                            **result,
                        }
                    ),
                    flush=True,
                )
        report["passes"].append(
            {
                "pass": pass_number,
                "startedAtUtc": started,
                "finishedAtUtc": (
                    prior_pass.get(
                        "finishedAtUtc", datetime.now(timezone.utc).isoformat()
                    )
                    if not tasks
                    else datetime.now(timezone.utc).isoformat()
                ),
                "clusters": sorted(results, key=lambda row: row["context"]),
            }
        )
        report["timestampUtc"] = datetime.now(timezone.utc).isoformat()
        report["status"] = (
            "INCOMPLETE"
            if any(
                cluster["status"] != "OBSERVED"
                for entry in report["passes"]
                for cluster in entry["clusters"]
            )
            else "OBSERVED_ONLY"
        )
        (output / "summary.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--context")
    target.add_argument("--all-contexts", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--passes", type=int, default=1, choices=range(1, 6))
    parser.add_argument("--workers", type=int, default=4, choices=range(1, 9))
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--correlation-id")
    args = parser.parse_args()
    if args.all_contexts:
        config = subprocess.run(
            ["kubectl", "config", "view", "-o", "json"],
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
        contexts = unique_contexts(json.loads(config.stdout))
        report = collect_fleet(
            contexts,
            args.output,
            args.passes,
            args.workers,
            args.resume,
            args.correlation_id,
        )
        print(
            json.dumps(
                {
                    "output": str(args.output),
                    "status": report["status"],
                    "correlationId": report["correlationId"],
                }
            ),
            flush=True,
        )
        return 2 if report["status"] == "INCOMPLETE" else 0
    if args.passes != 1 or args.resume:
        parser.error("--passes and --resume require --all-contexts")
    captured_at = datetime.now(timezone.utc).isoformat()
    inventory = collect(args.context, captured_at)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "capturedAtUtc": captured_at,
                "counts": inventory["counts"],
                "payloadSha256": inventory["payloadSha256"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
