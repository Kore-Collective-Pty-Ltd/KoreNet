#!/usr/bin/env python3
"""Collect read-only Kubernetes/ACR runtime receipts for production services.

The collector is deliberately conservative: Kubernetes readiness and digest agreement are
recorded as evidence, but VERIFIED is reserved for services that also have deployment,
build, and authenticated-readback evidence supplied or discoverable without mutation.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib import request as urlrequest
from urllib.error import HTTPError, URLError

TARGETS = [
    {
        "serviceName": "CRM",
        "namespace": "default",
        "kind": "deployment",
        "name": "crm-portal",
        "container": "crm-portal",
        "host": "crm.korenet.cloud",
    },
    {
        "serviceName": "KCM1",
        "namespace": "default",
        "kind": "deployment",
        "name": "kcm1-frontend",
        "container": "kcm1-frontend",
        "host": "kcm1.korenet.cloud",
    },
    {
        "serviceName": "KCM2",
        "namespace": "default",
        "kind": "deployment",
        "name": "cardportal",
        "container": "cardportal",
        "host": "kcm2.korenet.cloud",
    },
    {
        "serviceName": "Cards",
        "namespace": "korenet",
        "kind": "deployment",
        "name": "cards-portal",
        "container": "cards-portal",
        "host": "cards.korenet.cloud",
    },
    {
        "serviceName": "Treasury",
        "namespace": "default",
        "kind": "deployment",
        "name": "treasury",
        "container": "treasury",
        "host": "treasury.korenet.cloud",
    },
    {
        "serviceName": "NCD",
        "namespace": "default",
        "kind": "statefulset",
        "name": "ncd-portal",
        "container": "ncd-portal",
        "host": "ncd.korenet.cloud",
    },
    {
        "serviceName": "Wise",
        "namespace": "korenet",
        "kind": "deployment",
        "name": "korenet-akskoreneet-wise",
        "container": "wise",
        "host": "wise.korenet.cloud",
    },
    {
        "serviceName": "Payroll",
        "namespace": "default",
        "kind": "deployment",
        "name": "crm-portal",
        "container": "crm-portal",
        "host": "crm.korenet.cloud",
        "logicalModule": "crm-portal payroll employee-loading",
    },
    {
        "serviceName": "Benjii Prime",
        "namespace": "default",
        "kind": "deployment",
        "name": "benjii-prime",
        "container": "benjii-prime",
        "host": "benjii-prime.korenet.cloud",
    },
    {
        "serviceName": "KoreLedger",
        "namespace": "default",
        "kind": "deployment",
        "name": "koreledger",
        "container": "koreledger",
        "host": "ledger.korenet.cloud",
    },
    {
        "serviceName": "EventBus",
        "namespace": "korenet-copilot",
        "kind": "deployment",
        "name": "mcp-eventbus",
        "container": "mcp-eventbus",
        "host": None,
    },
    {
        "serviceName": "Fabric Gateway",
        "namespace": "korenet",
        "kind": "deployment",
        "name": "fabric-data",
        "container": "fabric-data",
        "host": "fabric.korenet.cloud",
    },
]

DIGEST_RE = re.compile(r"sha256:[a-f0-9]{64}")
HEX_RE = re.compile(r"^[a-f0-9]{7,40}$")


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def extract_digest(value: str | None) -> str | None:
    if not value:
        return None
    match = DIGEST_RE.search(value)
    return match.group(0) if match else None


def split_image(image: str) -> dict[str, str | None]:
    digest = extract_digest(image)
    without_digest = image.split("@sha256:", 1)[0]
    if ":" in without_digest.rsplit("/", 1)[-1]:
        repository, tag = without_digest.rsplit(":", 1)
    else:
        repository, tag = without_digest, None
    registry = repository.split("/", 1)[0] if "/" in repository else None
    repo_path = repository.split("/", 1)[1] if "/" in repository else repository
    return {
        "registry": registry,
        "repository": repository,
        "repositoryPath": repo_path,
        "tag": tag,
        "digest": digest,
    }


def selector_query(selector: dict[str, str]) -> str:
    return ",".join(f"{key}={value}" for key, value in sorted((selector or {}).items()))


def kubectl_json(
    context: str, namespace: str, args: list[str]
) -> tuple[dict[str, Any] | None, str | None]:
    cmd = ["kubectl", "--context", context, "-n", namespace, "get", *args, "-o", "json"]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        return (
            None,
            proc.stderr.strip()
            or proc.stdout.strip()
            or f"kubectl exited {proc.returncode}",
        )
    try:
        return json.loads(proc.stdout), None
    except json.JSONDecodeError as exc:
        return None, f"kubectl returned invalid JSON: {exc}"


def load_build_receipts(directory: Path | None) -> list[dict[str, Any]]:
    if not directory or not directory.exists():
        return []
    receipts = []
    for path in sorted(directory.rglob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict) and data.get("digest"):
            data["_path"] = str(path)
            receipts.append(data)
    return receipts


def workload_key(namespace: str | None, kind: str | None, name: str | None) -> str:
    return f"{namespace}/{kind}/{name}".lower()


def workload_container_image(
    workload: dict[str, Any], container_name: str
) -> str | None:
    containers = (
        ((workload.get("spec") or {}).get("template") or {}).get("spec") or {}
    ).get("containers") or []
    container = next(
        (item for item in containers if item.get("name") == container_name),
        containers[0] if containers else {},
    )
    return container.get("image")


def load_deployment_receipt_evidence(
    directory: Path | None,
) -> dict[str, dict[str, Any]]:
    """Load shallow pipeline rollout receipts and their captured workload snapshots.

    These receipts are evidence of a historical rollout observation, not proof that the
    current runtime was deployed by that run. Continuity is assessed separately by
    comparing the captured image reference with the live workload image reference.
    """
    if not directory or not directory.exists():
        return {}
    parsed: list[tuple[Path, dict[str, Any]]] = []
    for path in sorted(directory.rglob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict):
            parsed.append((path, data))
    evidence: dict[str, dict[str, Any]] = {}
    for path, data in parsed:
        site = str(data.get("site") or "").upper()
        if site and data.get("status") and (data.get("host") or data.get("workload")):
            entry = evidence.setdefault(
                site,
                {"receipt": data, "receiptPath": str(path), "capturedWorkloads": {}},
            )
            if "deployment-receipt" in path.name or not entry.get("receipt"):
                entry["receipt"] = data
                entry["receiptPath"] = str(path)
    for path, data in parsed:
        if data.get("kind") not in {"Deployment", "StatefulSet"}:
            continue
        metadata = data.get("metadata") or {}
        key = workload_key(
            metadata.get("namespace"), data.get("kind"), metadata.get("name")
        )
        for entry in evidence.values():
            if path.parent == Path(entry["receiptPath"]).parent:
                entry["capturedWorkloads"][key] = {"path": str(path), "workload": data}
    return evidence


def deployment_site_for_service(service_name: str) -> str:
    aliases = {"CARDS": "CARD", "PAYROLL": "CRM"}
    service = service_name.upper()
    return aliases.get(service, service)


def assess_deployment_receipt(
    target: dict[str, Any],
    live_image: str,
    deployment_evidence: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    site = deployment_site_for_service(target["serviceName"])
    entry = deployment_evidence.get(site)
    if not entry:
        return {
            "status": "NOT_AVAILABLE",
            "site": site,
            "reason": "no deployment rollout receipt supplied for service",
        }
    key = workload_key(target["namespace"], target["kind"], target["name"])
    captured = (entry.get("capturedWorkloads") or {}).get(key)
    receipt = entry.get("receipt") or {}
    result = {
        "site": site,
        "receipt": receipt,
        "receiptPath": entry.get("receiptPath"),
        "correlationId": receipt.get("correlationId"),
        "receiptStatus": receipt.get("status"),
        "healthPass": receipt.get("healthPass"),
    }
    if not captured:
        result.update(
            {
                "status": "INCOMPLETE",
                "reason": "rollout receipt lacks a captured workload snapshot for target",
            }
        )
        return result
    captured_image = workload_container_image(captured["workload"], target["container"])
    result.update(
        {
            "capturedWorkloadPath": captured.get("path"),
            "capturedImage": captured_image,
            "liveImage": live_image,
            "capturedImageDigest": extract_digest(captured_image),
        }
    )
    if captured_image and captured_image == live_image:
        result["status"] = "PASS_CURRENT"
    elif captured_image:
        result["status"] = "STALE"
        result["reason"] = (
            "captured rollout image reference differs from current live image reference"
        )
    else:
        result["status"] = "INCOMPLETE"
        result["reason"] = "captured workload snapshot lacks the target container image"
    return result


def receipt_matches_image(receipt: dict[str, Any], image: str) -> bool:
    receipt_image = receipt.get("image") or ""
    if not receipt_image:
        return False
    receipt_repo = receipt_image.split("@sha256:", 1)[0].split(":", 1)[0]
    image_repo = split_image(image)["repository"] or ""
    return receipt_repo == image_repo


def matching_build_receipts(
    receipts: list[dict[str, Any]], image: str
) -> list[dict[str, Any]]:
    matches = [receipt for receipt in receipts if receipt_matches_image(receipt, image)]
    return sorted(matches, key=lambda item: item.get("timestampUtc", ""), reverse=True)


def resolve_acr_tag(image: str, timeout: int = 20) -> tuple[str | None, str | None]:
    parts = split_image(image)
    if (
        parts["digest"]
        or not parts["tag"]
        or not parts["registry"]
        or not parts["repositoryPath"]
    ):
        return parts["digest"], None
    registry = str(parts["registry"]).split(".", 1)[0]
    image_ref = f"{parts['repositoryPath']}:{parts['tag']}"
    az_executable = shutil.which("az")
    if not az_executable:
        return None, "az executable not found on PATH"
    cmd = [
        az_executable,
        "acr",
        "repository",
        "show",
        "--name",
        registry,
        "--image",
        image_ref,
        "--query",
        "digest",
        "-o",
        "tsv",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        return (
            None,
            proc.stderr.strip()
            or proc.stdout.strip()
            or f"az exited {proc.returncode}",
        )
    digest = proc.stdout.strip()
    if not DIGEST_RE.fullmatch(digest):
        return None, f"unexpected ACR digest response for {image_ref}: {digest!r}"
    return digest, None


def commit_from_tag(tag: str | None) -> str | None:
    if not tag:
        return None
    lowered = tag.lower()
    candidates = re.findall(r"[a-f0-9]{40}", lowered)
    if HEX_RE.fullmatch(lowered):
        candidates.append(lowered)
    else:
        suffix = lowered.rsplit("-", 1)[-1]
        if HEX_RE.fullmatch(suffix):
            candidates.append(suffix)
    candidates = list(dict.fromkeys(candidates))
    for candidate in candidates:
        if len(candidate) == 40:
            return candidate
        proc = subprocess.run(
            ["git", "rev-parse", candidate], capture_output=True, text=True, timeout=10
        )
        if proc.returncode == 0:
            value = proc.stdout.strip().splitlines()[0]
            if re.fullmatch(r"[a-f0-9]{40}", value) and value.startswith(candidate):
                return value
    return None


def infer_commit_from_tag(image: str) -> str | None:
    return commit_from_tag(split_image(image)["tag"])


def resolve_acr_image_metadata(image: str, timeout: int = 30) -> dict[str, Any]:
    parts = split_image(image)
    if not parts["registry"] or not parts["repositoryPath"]:
        return {"digest": None, "tags": [], "error": "image is not registry-qualified"}
    az_executable = shutil.which("az")
    if not az_executable:
        return {"digest": None, "tags": [], "error": "az executable not found on PATH"}
    registry = str(parts["registry"]).split(".", 1)[0]
    repository = str(parts["repositoryPath"])
    if parts["digest"]:
        cmd = [
            az_executable,
            "acr",
            "manifest",
            "list-metadata",
            "--registry",
            registry,
            "--name",
            repository,
            "--orderby",
            "time_desc",
            "--top",
            "100",
            "-o",
            "json",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if proc.returncode != 0:
            return {
                "digest": parts["digest"],
                "tags": [],
                "error": proc.stderr.strip()
                or proc.stdout.strip()
                or f"az exited {proc.returncode}",
            }
        try:
            manifests = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            return {
                "digest": parts["digest"],
                "tags": [],
                "error": f"invalid ACR metadata JSON: {exc}",
            }
        match = next(
            (item for item in manifests if item.get("digest") == parts["digest"]), None
        )
        return {
            "digest": parts["digest"],
            "tags": (match or {}).get("tags") or [],
            "createdTime": (match or {}).get("createdTime"),
            "lastUpdateTime": (match or {}).get("lastUpdateTime"),
            "error": None if match else "digest not found in first 100 ACR manifests",
        }
    digest, error = resolve_acr_tag(image, timeout=timeout)
    return {
        "digest": digest,
        "tags": [parts["tag"]] if parts.get("tag") else [],
        "error": error,
    }


def probe_health(host: str | None, timeout: float = 8.0) -> dict[str, Any]:
    if not host:
        return {"status": "NOT_CHECKED", "reason": "no public host configured"}
    url = f"https://{host}/health"
    try:
        with urlrequest.urlopen(url, timeout=timeout) as response:
            body = response.read(4096).decode("utf-8", "replace")
            return {
                "status": "PASS" if response.status == 200 else "FAIL",
                "url": url,
                "httpStatus": response.status,
                "bodySha256Length": len(body),
                "bodyExcerpt": body[:1000],
            }
    except HTTPError as exc:
        return {"status": "FAIL", "url": url, "httpStatus": exc.code, "error": str(exc)}
    except (URLError, TimeoutError, OSError) as exc:
        return {"status": "FAIL", "url": url, "error": str(exc)}


def owner_uids(obj: dict[str, Any]) -> set[str]:
    return {
        str(owner.get("uid"))
        for owner in ((obj.get("metadata") or {}).get("ownerReferences") or [])
        if owner.get("uid")
    }


def replicasets_for_deployment(
    workload: dict[str, Any], replicasets: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    workload_uid = str((workload.get("metadata") or {}).get("uid"))
    return [rs for rs in replicasets if workload_uid in owner_uids(rs)]


def pods_for_workload(
    workload: dict[str, Any],
    workload_kind: str,
    pods: list[dict[str, Any]],
    replicasets: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    workload_uid = str((workload.get("metadata") or {}).get("uid"))
    if workload_kind.lower() == "deployment":
        allowed_rs_uids = {
            str((rs.get("metadata") or {}).get("uid"))
            for rs in replicasets_for_deployment(workload, replicasets)
        }
        return [pod for pod in pods if owner_uids(pod) & allowed_rs_uids]
    return [pod for pod in pods if workload_uid in owner_uids(pod)]


def runtime_container_statuses(
    pods: list[dict[str, Any]], container_name: str
) -> list[dict[str, Any]]:
    rows = []
    for pod in pods:
        statuses = (pod.get("status") or {}).get("containerStatuses") or []
        status = next(
            (item for item in statuses if item.get("name") == container_name), None
        )
        rows.append(
            {
                "podName": (pod.get("metadata") or {}).get("name"),
                "podUid": (pod.get("metadata") or {}).get("uid"),
                "phase": (pod.get("status") or {}).get("phase"),
                "podStartTime": (pod.get("status") or {}).get("startTime"),
                "containerReady": bool(status and status.get("ready")),
                "restartCount": (status or {}).get("restartCount"),
                "imageID": (status or {}).get("imageID"),
                "runtimeDigest": extract_digest((status or {}).get("imageID")),
            }
        )
    return rows


def observed_runtime_start_time(pods: list[dict[str, Any]]) -> str | None:
    starts = sorted(
        filter(None, [(pod.get("status") or {}).get("startTime") for pod in pods])
    )
    return starts[0] if starts else None


def evaluate_receipt(
    target: dict[str, Any],
    workload: dict[str, Any] | None,
    workload_error: str | None,
    pods: list[dict[str, Any]],
    build_receipts: list[dict[str, Any]],
    verification_time: str,
    correlation_id: str,
    health_probe: dict[str, Any] | None = None,
    acr_digest: str | None = None,
    acr_error: str | None = None,
    acr_metadata: dict[str, Any] | None = None,
    deployment_receipt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    evidence_issues: list[str] = []
    service = target["serviceName"]
    if workload_error or workload is None:
        return {
            "serviceName": service,
            "environment": "production",
            "commitSha": None,
            "buildId": None,
            "artifactDigest": None,
            "runtimeDigest": None,
            "deploymentId": None,
            "deploymentTimestampUtc": None,
            "healthStatus": "NOT_VERIFIED",
            "readinessStatus": "NOT_VERIFIED",
            "sourceRuntimeDrift": None,
            "correlationId": correlation_id,
            "evidenceSource": {
                "kubernetes": f"{target['namespace']}/{target['kind']}/{target['name']}"
            },
            "verificationTimestampUtc": verification_time,
            "verificationStatus": "BLOCKED",
            "blockingReason": workload_error or "workload not found",
        }

    spec = workload.get("spec") or {}
    template = spec.get("template") or {}
    template_spec = template.get("spec") or {}
    containers = template_spec.get("containers") or []
    container = next(
        (item for item in containers if item.get("name") == target["container"]),
        containers[0] if containers else {},
    )
    image = container.get("image") or ""
    spec_digest = extract_digest(image)
    artifact_digest = spec_digest or acr_digest
    rows = runtime_container_statuses(pods, target["container"])
    runtime_digests = sorted(filter(None, {row["runtimeDigest"] for row in rows}))
    runtime_digest = runtime_digests[0] if len(runtime_digests) == 1 else None
    if len(runtime_digests) > 1:
        evidence_issues.append("multiple runtime digests across replicas")
    if not rows:
        evidence_issues.append("no running pod container statuses found")
    if not artifact_digest:
        evidence_issues.append("artifact digest unavailable")
        if acr_error:
            evidence_issues.append(f"ACR digest resolution failed: {acr_error}")
    if artifact_digest and runtime_digest:
        drift = 0 if artifact_digest == runtime_digest else 1
    else:
        drift = None
        evidence_issues.append("artifact/runtime digest comparison incomplete")

    desired = spec.get("replicas")
    status = workload.get("status") or {}
    ready_replicas = status.get("readyReplicas") or 0
    updated_replicas = status.get("updatedReplicas") or 0
    available_replicas = status.get("availableReplicas") or 0
    all_containers_ready = bool(rows) and all(
        row["containerReady"] and row["phase"] == "Running" for row in rows
    )
    rollout_ready = bool(
        desired is not None
        and ready_replicas == desired
        and updated_replicas == desired
        and available_replicas == desired
    )
    readiness = "PASS" if rollout_ready and all_containers_ready else "FAIL"
    health = "PASS" if all_containers_ready else "FAIL"
    if health_probe:
        probe_status = health_probe.get("status")
        if probe_status == "PASS":
            probe_body = str(health_probe.get("bodyExcerpt") or "").lower()
            if "process_liveness" in probe_body or "no dependency checks" in probe_body:
                evidence_issues.append(
                    "public health endpoint is process-liveness only and does not verify dependencies or business readiness"
                )
        elif probe_status == "NOT_CHECKED":
            evidence_issues.append(
                health_probe.get("reason", "health endpoint not checked")
            )
        else:
            health = "FAIL"
            evidence_issues.append(
                f"public health probe failed: {health_probe.get('httpStatus') or health_probe.get('error')}"
            )

    matched_receipts = matching_build_receipts(build_receipts, image)
    matching_exact = [r for r in matched_receipts if r.get("digest") == artifact_digest]
    build_receipt = matching_exact[0] if matching_exact else None
    latest_receipt = matched_receipts[0] if matched_receipts else None
    commit_sha = infer_commit_from_tag(image)
    if not commit_sha and acr_metadata:
        for tag in acr_metadata.get("tags") or []:
            commit_sha = commit_from_tag(tag)
            if commit_sha:
                break
    build_id = None
    if build_receipt:
        commit_sha = build_receipt.get("sourceSha") or commit_sha
        build_id = build_receipt.get("workflowRunId")
    if latest_receipt and not build_receipt:
        evidence_issues.append(
            "latest matching build receipt digest does not match the deployed artifact digest"
        )
    if not commit_sha:
        evidence_issues.append("commit SHA not evidenced")
    if not build_id:
        evidence_issues.append("build ID not evidenced for deployed artifact digest")
    if deployment_receipt and deployment_receipt.get("status") == "PASS_CURRENT":
        evidence_issues.append(
            "deployment receipt is current but shallow: immutable deployment id, timestamp, and artifact digest are not recorded by the pipeline receipt"
        )
    elif deployment_receipt and deployment_receipt.get("status") == "STALE":
        evidence_issues.append(
            "supplied deployment receipt is stale: it does not match the current live image reference"
        )
    elif deployment_receipt and deployment_receipt.get("status") == "INCOMPLETE":
        evidence_issues.append(
            f"supplied deployment receipt is incomplete: {deployment_receipt.get('reason')}"
        )
    else:
        evidence_issues.append(
            "deployment execution receipt unavailable; Kubernetes rollout observation is not deployment proof"
        )
    evidence_issues.append(
        "authenticated production readback not performed by read-only collector"
    )

    if readiness == "FAIL" or health == "FAIL" or drift == 1:
        verification_status = "FAILED"
    elif workload_error:
        verification_status = "BLOCKED"
    else:
        verification_status = "PARTIALLY_VERIFIED"

    return {
        "serviceName": service,
        "environment": "production",
        "commitSha": commit_sha,
        "buildId": build_id,
        "artifactDigest": artifact_digest,
        "runtimeDigest": runtime_digest,
        "deploymentId": (workload.get("metadata") or {}).get("uid"),
        "deploymentTimestampUtc": None,
        "healthStatus": health,
        "readinessStatus": readiness,
        "sourceRuntimeDrift": drift,
        "correlationId": correlation_id,
        "evidenceSource": {
            "kubernetes": {
                "namespace": target["namespace"],
                "kind": target["kind"],
                "name": target["name"],
                "container": target["container"],
                "image": image,
                "desiredReplicas": desired,
                "readyReplicas": ready_replicas,
                "updatedReplicas": updated_replicas,
                "availableReplicas": available_replicas,
                "pods": rows,
                "observedRuntimeStartTimeUtc": observed_runtime_start_time(pods),
            },
            "healthProbe": health_probe,
            "acrMetadata": acr_metadata,
            "buildReceipt": build_receipt,
            "latestMatchingBuildReceipt": latest_receipt,
            "deploymentReceipt": deployment_receipt,
            "logicalModule": target.get("logicalModule"),
        },
        "verificationTimestampUtc": verification_time,
        "verificationStatus": verification_status,
        "evidenceIssues": evidence_issues,
    }


def collect(
    context: str,
    targets: list[dict[str, Any]],
    build_receipt_dir: Path | None,
    resolve_acr: bool,
    http_probe: bool,
    deployment_receipt_dir: Path | None = None,
) -> dict[str, Any]:
    verification_time = utcnow()
    receipts = load_build_receipts(build_receipt_dir)
    deployment_evidence = load_deployment_receipt_evidence(deployment_receipt_dir)
    acr_metadata_cache: dict[str, dict[str, Any]] = {}
    output = []
    for target in targets:
        correlation_id = str(uuid.uuid4())
        workload, workload_error = kubectl_json(
            context, target["namespace"], [f"{target['kind']}/{target['name']}"]
        )
        pods: list[dict[str, Any]] = []
        if workload and not workload_error:
            selector = ((workload.get("spec") or {}).get("selector") or {}).get(
                "matchLabels"
            ) or {}
            label_query = selector_query(selector)
            pod_list, pod_error = (
                kubectl_json(context, target["namespace"], ["pods", "-l", label_query])
                if label_query
                else (None, "workload selector missing")
            )
            candidate_pods = (pod_list or {}).get("items") or []
            replicasets: list[dict[str, Any]] = []
            if target["kind"].lower() == "deployment" and label_query:
                rs_list, rs_error = kubectl_json(
                    context, target["namespace"], ["replicasets", "-l", label_query]
                )
                if rs_list:
                    replicasets = rs_list.get("items") or []
                elif rs_error:
                    workload_error = rs_error
            if pod_list:
                pods = pods_for_workload(
                    workload, target["kind"], candidate_pods, replicasets
                )
            elif pod_error:
                workload_error = pod_error
        image = ""
        if workload:
            containers = (
                ((workload.get("spec") or {}).get("template") or {}).get("spec") or {}
            ).get("containers") or []
            container = next(
                (
                    item
                    for item in containers
                    if item.get("name") == target["container"]
                ),
                containers[0] if containers else {},
            )
            image = container.get("image") or ""
        acr_metadata = None
        acr_digest = None
        acr_error = None
        if resolve_acr and image:
            if image not in acr_metadata_cache:
                acr_metadata_cache[image] = resolve_acr_image_metadata(image)
            acr_metadata = acr_metadata_cache[image]
            acr_digest = acr_metadata.get("digest")
            acr_error = acr_metadata.get("error")
        probe = (
            probe_health(target.get("host"))
            if http_probe
            else {"status": "NOT_CHECKED", "reason": "HTTP probe disabled"}
        )
        deployment_receipt = (
            assess_deployment_receipt(target, image, deployment_evidence)
            if workload
            else None
        )
        output.append(
            evaluate_receipt(
                target,
                workload,
                workload_error,
                pods,
                receipts,
                verification_time,
                correlation_id,
                probe,
                acr_digest,
                acr_error,
                acr_metadata,
                deployment_receipt,
            )
        )
    return {
        "generatedAtUtc": verification_time,
        "environment": "production",
        "collector": "Scripts/collect_runtime_receipts.py",
        "clusterContext": context,
        "requiredIntegrityChecks": [
            "artifactDigest == runtimeDigest",
            "sourceRuntimeDrift == 0",
            "healthStatus == PASS",
            "readinessStatus == PASS",
        ],
        "receipts": output,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Collect read-only production runtime receipts"
    )
    parser.add_argument("--context", default="akskoreneet")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--build-receipt-dir", type=Path)
    parser.add_argument("--deployment-receipt-dir", type=Path)
    parser.add_argument("--resolve-acr", action="store_true")
    parser.add_argument("--http-probe", action="store_true")
    parser.add_argument(
        "--include-not-applicable",
        action="store_true",
        help="Include explicit KCM2/Payroll/SuperNodes applicability notes",
    )
    args = parser.parse_args(argv)

    targets = list(TARGETS)
    result = collect(
        args.context,
        targets,
        args.build_receipt_dir,
        args.resolve_acr,
        args.http_probe,
        args.deployment_receipt_dir,
    )
    if args.include_not_applicable:
        result.setdefault("applicabilityNotes", []).append(
            {
                "serviceName": "SuperNodes",
                "verificationStatus": "BLOCKED",
                "reason": "SuperNodes are registry/control-plane participants, not a single production Kubernetes workload; use config/supernodes certification evidence. Canonical matrix currently requires separate review and must not be inferred from pod readiness.",
            }
        )
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
