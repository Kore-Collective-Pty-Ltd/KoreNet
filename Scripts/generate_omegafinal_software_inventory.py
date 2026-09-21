#!/usr/bin/env python3
"""Collect an evidence-hashed OmegaFinal software/cloud inventory from AKS."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "korenet.omegafinal-observed-software-inventory/v1"
WORKLOAD_KINDS = ("deployment", "statefulset", "daemonset")


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha256(value: object) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _kubectl(context: str, *args: str) -> dict[str, Any]:
    result = subprocess.run(
        ["kubectl", "--context", context, *args, "-o", "json"],
        capture_output=True,
        text=True,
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
) -> dict[str, Any]:
    workloads: list[dict[str, Any]] = []
    images: set[str] = set()
    namespaces: set[str] = set()
    for item in workloads_payload["items"]:
        metadata = item.get("metadata") or {}
        spec = item.get("spec") or {}
        status = item.get("status") or {}
        template = (spec.get("template") or {}).get("spec") or {}
        containers = template.get("containers") or []
        record_images = sorted(
            str(container.get("image"))
            for container in containers
            if container.get("image")
        )
        images.update(record_images)
        namespace = str(metadata.get("namespace") or "default")
        namespaces.add(namespace)
        kind = str(item.get("kind") or "")
        workloads.append(
            {
                "kind": kind,
                "namespace": namespace,
                "name": str(metadata.get("name") or ""),
                "images": record_images,
                "desiredReplicas": spec.get("replicas"),
                "readyReplicas": status.get("numberReady", status.get("readyReplicas")),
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
    evidence_hashes = {name: _sha256(records) for name, records in sections.items()}
    inventory = {
        "schema": SCHEMA,
        "capturedAtUtc": captured_at_utc,
        "source": {
            "type": "KUBERNETES_API_READ",
            "context": context,
            "commands": [
                "kubectl get deployment,statefulset,daemonset -A -o json",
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
    inventory["payloadSha256"] = _sha256(inventory)
    return inventory


def collect(context: str, captured_at_utc: str) -> dict[str, Any]:
    return build_inventory(
        context=context,
        captured_at_utc=captured_at_utc,
        workloads_payload=_kubectl(
            context, "get", "deployment,statefulset,daemonset", "-A"
        ),
        ingresses_payload=_kubectl(context, "get", "ingress", "-A"),
        nodes_payload=_kubectl(context, "get", "node"),
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--context", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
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
