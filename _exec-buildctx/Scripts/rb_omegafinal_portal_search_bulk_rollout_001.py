#!/usr/bin/env python3
"""Governed bulk rollout for Benjii Prime, Search catalog, and Approvals auth."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import rb_approvals_portal_auth_repair_001 as approvals

RUNBOOK_ID = "RB-OMEGAFINAL-PORTAL-SEARCH-BULK-ROLLOUT-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
BENJII_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/benjii-prime@sha256:[a-f0-9]{64}$"
)
SEARCH_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/search-events@sha256:[a-f0-9]{64}$"
)
BENJII_INGRESS = Path("services/benjii-prime/ingress.yaml")
TARGETS = (
    ("default", "benjii-prime", "benjii-prime"),
    ("default", "search-events", "search-events"),
)
SEARCH_DOMAINS = (
    "kcm1.korenet.cloud",
    "kcm2.korenet.cloud",
    "treasury.korenet.cloud",
    "swift.korenet.cloud",
    "crm.korenet.cloud",
    "ncd.korenet.cloud",
    "pog.korenet.cloud",
    "trading.korenet.cloud",
    "trading1.korenet.cloud",
    "korebank.cloud",
    "verify.korenet.cloud",
)
BENJII_HOSTS = {"benjii-prime.korenet.cloud", "benjiiprime.korenet.cloud"}


class RunbookError(RuntimeError):
    """Fail-closed bulk rollout error."""


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "omegafinal.portal_search.bulk_rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": True,
                **extra,
            },
            indent=2,
        )
    )


def run(args: list[str], timeout: int = 600) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def kubectl_json(args: list[str]) -> dict[str, Any]:
    result = run(["kubectl", *args])
    if result.returncode != 0:
        raise RunbookError((result.stderr or result.stdout)[-2000:])
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError("kubectl returned malformed JSON") from error


def deployment(namespace: str, name: str) -> dict[str, Any]:
    return kubectl_json(["-n", namespace, "get", "deployment", name, "-o", "json"])


def deployment_image(document: dict[str, Any], container: str) -> str:
    for item in (
        document.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers", [])
    ):
        if item.get("name") == container:
            return str(item.get("image", ""))
    raise RunbookError(f"Container {container} is missing from deployment")


def set_image(namespace: str, name: str, container: str, image: str) -> None:
    result = run(
        [
            "kubectl",
            "-n",
            namespace,
            "set",
            "image",
            f"deployment/{name}",
            f"{container}={image}",
        ]
    )
    if result.returncode != 0:
        raise RunbookError((result.stderr or result.stdout)[-2000:])


def rollout(namespace: str, name: str) -> None:
    result = run(
        [
            "kubectl",
            "-n",
            namespace,
            "rollout",
            "status",
            f"deployment/{name}",
            "--timeout=300s",
        ]
    )
    if result.returncode != 0:
        raise RunbookError((result.stderr or result.stdout)[-2000:])


def apply_manifest(path: Path, *, dry_run: bool = False) -> None:
    args = ["kubectl", "apply"]
    if dry_run:
        args.append("--dry-run=server")
    args.extend(["-f", str(path)])
    result = run(args)
    if result.returncode != 0:
        raise RunbookError((result.stderr or result.stdout)[-2000:])


def restore_ingress_spec(document: dict[str, Any]) -> None:
    metadata = document.get("metadata", {})
    patch = json.dumps(
        {
            "metadata": {
                "annotations": metadata.get("annotations", {}),
                "labels": metadata.get("labels", {}),
            },
            "spec": document.get("spec", {}),
        }
    )
    result = run(
        [
            "kubectl",
            "-n",
            "default",
            "patch",
            "ingress",
            "benjii-prime",
            "--type=merge",
            "-p",
            patch,
        ]
    )
    if result.returncode != 0:
        raise RunbookError((result.stderr or result.stdout)[-2000:])


def verify_ingress_ownership(*, require_all_hosts: bool) -> dict[str, list[str]]:
    documents = kubectl_json(["get", "ingress", "-A", "-o", "json"])
    owners: dict[str, list[str]] = {host: [] for host in BENJII_HOSTS}
    for item in documents.get("items", []):
        identity = f"{item.get('metadata', {}).get('namespace')}/{item.get('metadata', {}).get('name')}"
        for rule in item.get("spec", {}).get("rules", []):
            host = rule.get("host")
            if host in owners:
                owners[host].append(identity)
    unexpected = {
        host: identities
        for host, identities in owners.items()
        if any(identity != "default/benjii-prime" for identity in identities)
    }
    if unexpected:
        raise RunbookError(f"Benjii ingress host collision detected: {unexpected}")
    if require_all_hosts and any(
        owners[host] != ["default/benjii-prime"] for host in BENJII_HOSTS
    ):
        raise RunbookError(f"Benjii ingress ownership verification failed: {owners}")
    return owners


def get_json(url: str) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=15) as response:
        if response.status != 200:
            raise RunbookError(f"GET {url} returned HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))


def get_html(url: str) -> str:
    with urllib.request.urlopen(url, timeout=15) as response:
        content_type = response.headers.get("Content-Type", "")
        body = response.read().decode("utf-8", errors="replace")
        if (
            response.status != 200
            or "text/html" not in content_type
            or "Benjii Prime" not in body
        ):
            raise RunbookError(f"HTML verification failed for {url}")
        return body


def verify_search() -> dict[str, Any]:
    export = get_json("https://search.korenet.cloud/api/v1/search/catalog")
    records = {record.get("domain"): record for record in export.get("records", [])}
    if set(records) != set(SEARCH_DOMAINS):
        raise RunbookError("Search catalog domain membership mismatch")
    for domain in SEARCH_DOMAINS:
        record = records[domain]
        if not all(
            (
                record.get("indexed") is True,
                record.get("catalogEntryPresent") is True,
                record.get("searchVisible") is True,
                record.get("searchResultValidatorStatus") == "PASS",
                bool(record.get("sourceRecordId")),
            )
        ):
            raise RunbookError(f"Search catalog verification failed for {domain}")
        query = get_json(
            "https://search.korenet.cloud/api/v1/search/catalog/query?query="
            + urllib.parse.quote(domain)
        )
        if (
            query.get("resultCount") != 1
            or query.get("searchResultValidatorStatus") != "PASS"
        ):
            raise RunbookError(f"Search query verification failed for {domain}")
    return {
        "catalogId": export.get("catalogId"),
        "validatedDomains": len(SEARCH_DOMAINS),
    }


def active_pod_uids(namespace: str, dep: dict[str, Any]) -> set[str]:
    selector = dep.get("spec", {}).get("selector", {}).get("matchLabels", {})
    label_selector = ",".join(f"{key}={value}" for key, value in selector.items())
    pods = kubectl_json(
        ["-n", namespace, "get", "pods", "-l", label_selector, "-o", "json"]
    ).get("items", [])
    return {
        str(pod.get("metadata", {}).get("uid"))
        for pod in pods
        if not pod.get("metadata", {}).get("deletionTimestamp")
    }


def verify_pods(
    namespace: str,
    deployment_name: str,
    expected_image: str,
    previous_uids: set[str],
    require_new_uids: bool,
) -> dict[str, Any]:
    dep = deployment(namespace, deployment_name)
    desired = int(dep.get("spec", {}).get("replicas", 1))
    status = dep.get("status", {})
    if not all(
        int(status.get(key, 0)) == desired
        for key in ("updatedReplicas", "readyReplicas", "availableReplicas")
    ):
        raise RunbookError(
            f"Deployment {namespace}/{deployment_name} is not fully ready"
        )
    selector = dep.get("spec", {}).get("selector", {}).get("matchLabels", {})
    label_selector = ",".join(f"{key}={value}" for key, value in selector.items())
    pods = kubectl_json(
        ["-n", namespace, "get", "pods", "-l", label_selector, "-o", "json"]
    ).get("items", [])
    active = []
    active_uids = []
    for pod in pods:
        if pod.get("metadata", {}).get("deletionTimestamp"):
            continue
        statuses = pod.get("status", {}).get("containerStatuses", [])
        for container_status in statuses:
            if container_status.get("image") == expected_image or container_status.get(
                "imageID", ""
            ).endswith(expected_image.split("@")[-1]):
                if (
                    container_status.get("ready") is not True
                    or int(container_status.get("restartCount", 0)) != 0
                ):
                    raise RunbookError(
                        f"Pod {pod['metadata']['name']} is not cleanly ready"
                    )
                active.append(pod["metadata"]["name"])
                active_uids.append(pod["metadata"]["uid"])
    if len(set(active)) != desired:
        raise RunbookError(
            f"Deployment {namespace}/{deployment_name} has stale or unexpected active pods"
        )
    if require_new_uids and previous_uids.intersection(active_uids):
        raise RunbookError(
            f"Deployment {namespace}/{deployment_name} retained stale pod UIDs"
        )
    return {
        "desired": desired,
        "pods": sorted(set(active)),
        "podUids": sorted(active_uids),
        "restartCount": 0,
        "newPodUidsRequired": require_new_uids,
    }


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")
    try:
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is not valid JSON") from error
    intent = parameters.get("executionIntentObject")
    benjii_image = parameters.get("benjiiImage")
    search_image = parameters.get("searchImage")
    ingress_hash = parameters.get("benjiiIngressSha256")
    if not isinstance(intent, dict) or not intent:
        raise RunbookError("executionIntentObject must be a non-empty object")
    if not isinstance(benjii_image, str) or not BENJII_IMAGE_RE.fullmatch(benjii_image):
        raise RunbookError("benjiiImage must be an immutable approved digest")
    if not isinstance(search_image, str) or not SEARCH_IMAGE_RE.fullmatch(search_image):
        raise RunbookError("searchImage must be an immutable approved digest")
    repo_root = Path(os.getenv("REPO_ROOT", Path.cwd()))
    ingress_path = repo_root / BENJII_INGRESS
    if not ingress_path.is_file() or ingress_hash != sha256(ingress_path):
        raise RunbookError("Benjii ingress SHA-256 mismatch")

    images = {"benjii-prime": benjii_image, "search-events": search_image}
    verify_ingress_ownership(require_all_hosts=False)
    previous_ingress = kubectl_json(
        ["-n", "default", "get", "ingress", "benjii-prime", "-o", "json"]
    )
    previous_deployments = {
        name: deployment(namespace, name) for namespace, name, _container in TARGETS
    }
    previous = {
        name: deployment_image(previous_deployments[name], container)
        for _namespace, name, container in TARGETS
    }
    previous_uids = {
        name: active_pod_uids(namespace, previous_deployments[name])
        for namespace, name, _container in TARGETS
    }
    changed_images = {
        name: previous[name] != images[name] for _namespace, name, _container in TARGETS
    }
    plan = {
        "images": images,
        "previousImages": previous,
        "imageChangesRequired": changed_images,
        "benjiiIngressSha256": ingress_hash,
    }
    if parameters.get("execute") is not True:
        apply_manifest(ingress_path, dry_run=True)
        approvals.repair({"executionIntentObject": intent, "execute": False})
        emit(
            "COMPLETED",
            correlation_id,
            "Bulk rollout dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    changed: list[tuple[str, str, str]] = []
    try:
        apply_manifest(ingress_path, dry_run=True)
        apply_manifest(ingress_path)
        verify_ingress_ownership(require_all_hosts=True)
        for namespace, name, container in TARGETS:
            if changed_images[name]:
                set_image(namespace, name, container, images[name])
                changed.append((namespace, name, container))
            rollout(namespace, name)

        validation = {
            "benjiiCanonical": len(get_html("https://benjii-prime.korenet.cloud/")),
            "benjiiAlias": len(get_html("https://benjiiprime.korenet.cloud/")),
            "search": verify_search(),
            "pods": {
                name: verify_pods(
                    namespace,
                    name,
                    images[name],
                    previous_uids[name],
                    changed_images[name],
                )
                for namespace, name, _container in TARGETS
            },
        }
        approvals_params = {"executionIntentObject": intent, "execute": True}
        if approvals.repair(approvals_params) != 0:
            raise RunbookError("Approvals auth repair failed")
    except Exception as error:
        rollback = []
        for namespace, name, container in reversed(changed):
            result = run(
                [
                    "kubectl",
                    "-n",
                    namespace,
                    "set",
                    "image",
                    f"deployment/{name}",
                    f"{container}={previous[name]}",
                ]
            )
            rollback.append(
                {"deployment": f"{namespace}/{name}", "exitCode": result.returncode}
            )
            if result.returncode == 0:
                try:
                    rollout(namespace, name)
                except Exception as rollback_error:
                    rollback[-1]["rolloutError"] = str(rollback_error)
        try:
            restore_ingress_spec(previous_ingress)
            rollback.append({"ingress": "default/benjii-prime", "restored": True})
        except Exception as rollback_error:
            rollback.append(
                {
                    "ingress": "default/benjii-prime",
                    "restored": False,
                    "error": str(rollback_error),
                }
            )
        emit(
            "FAILED",
            correlation_id,
            "Bulk rollout failed; workload rollback attempted",
            error=str(error),
            rollback=rollback,
        )
        return 12

    emit(
        "COMPLETED",
        correlation_id,
        "Bulk rollout completed",
        mode="EXECUTE",
        plan=plan,
        validation=validation,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("REJECTED", os.getenv("KORENET_CORRELATION_ID", ""), str(error))
        raise SystemExit(2) from error
