#!/usr/bin/env python3
"""Recreate the stale Bitcoin StatefulSet pod without replacing its PVC."""

from __future__ import annotations

import json
import os
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-HEALTH-RESTART-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SERVICE_ID = "korenet-akskoreneet-bitcoin-node"
NAMESPACE = "korenet"
STATEFULSET = SERVICE_ID
POD = f"{STATEFULSET}-0"
PVC = f"bitcoin-data-{POD}"
LEGACY_IMAGE = "korenetsacr.azurecr.io/korebtc-node:27.0-1.0.0"
SERVICE_ACCOUNT_ROOT = Path("/var/run/secrets/kubernetes.io/serviceaccount")
KUBERNETES_API = f"https://kubernetes.default.svc/api/v1/namespaces/{NAMESPACE}/pods/{POD}"


class RunbookError(RuntimeError):
    pass


def run(args: list[str], timeout: int = 60) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["kubectl", *args], capture_output=True, text=True, timeout=timeout
    )


def require(result: subprocess.CompletedProcess[str], operation: str) -> str:
    if result.returncode != 0:
        raise RunbookError(
            f"{operation} failed: {(result.stderr or result.stdout)[-2000:]}"
        )
    return result.stdout


def get_resource(kind: str, name: str) -> dict[str, Any]:
    result = run(["get", kind, name, "-n", NAMESPACE, "-o", "json"])
    output = require(result, f"read {kind}/{NAMESPACE}/{name}")
    try:
        return json.loads(output)
    except json.JSONDecodeError as error:
        raise RunbookError(f"Malformed Kubernetes JSON for {kind}/{name}") from error


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "workload.health.restart",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "target": f"statefulset/{NAMESPACE}/{STATEFULSET}",
                **extra,
            },
            indent=2,
        ),
        flush=True,
    )


def delete_pod_with_uid(pod_uid: str) -> None:
    token = (SERVICE_ACCOUNT_ROOT / "token").read_text(encoding="utf-8").strip()
    if not token:
        raise RunbookError("Kubernetes service-account token is empty")
    request = urllib.request.Request(
        KUBERNETES_API,
        data=json.dumps(
            {
                "apiVersion": "v1",
                "kind": "DeleteOptions",
                "preconditions": {"uid": pod_uid},
                "propagationPolicy": "Foreground",
            },
            separators=(",", ":"),
        ).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="DELETE",
    )
    context = ssl.create_default_context(cafile=str(SERVICE_ACCOUNT_ROOT / "ca.crt"))
    try:
        with urllib.request.urlopen(request, context=context, timeout=30) as response:
            if response.status not in {200, 202}:
                raise RunbookError(
                    f"Kubernetes pod delete returned HTTP {response.status}"
                )
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[-1000:]
        raise RunbookError(
            f"UID-preconditioned pod delete failed: HTTP {error.code}: {detail}"
        ) from error
    finally:
        token = ""


def preflight(parameters: dict[str, Any]) -> dict[str, str]:
    if parameters.get("serviceId") != SERVICE_ID:
        raise RunbookError(f"serviceId must be exactly {SERVICE_ID}")
    reason = parameters.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        raise RunbookError("reason is required")

    statefulset = get_resource("statefulset", STATEFULSET)
    pod = get_resource("pod", POD)
    pvc = get_resource("pvc", PVC)
    current_revision = statefulset.get("status", {}).get("currentRevision")
    update_revision = statefulset.get("status", {}).get("updateRevision")
    pod_revision = pod.get("metadata", {}).get("labels", {}).get(
        "controller-revision-hash"
    )
    waiting_reason = (
        pod.get("status", {})
        .get("containerStatuses", [{}])[0]
        .get("state", {})
        .get("waiting", {})
        .get("reason")
    )
    pod_image = (pod.get("spec", {}).get("containers") or [{}])[0].get("image")
    if not update_revision or current_revision == update_revision:
        raise RunbookError("StatefulSet has no pending revision to recover")
    if not pod_revision or pod_revision == update_revision:
        raise RunbookError("Pod is not stale relative to the desired revision")
    recoverable_failure = waiting_reason == "CreateContainerConfigError" or (
        waiting_reason == "CrashLoopBackOff" and pod_image == LEGACY_IMAGE
    )
    if not recoverable_failure:
        raise RunbookError("Pod is not in a recognized stale-image failure state")
    if pvc.get("status", {}).get("phase") != "Bound":
        raise RunbookError("Bitcoin PVC is not Bound")
    pod_uid = pod.get("metadata", {}).get("uid")
    pvc_uid = pvc.get("metadata", {}).get("uid")
    volume_name = pvc.get("spec", {}).get("volumeName")
    if not all(isinstance(value, str) and value for value in (pod_uid, pvc_uid, volume_name)):
        raise RunbookError("Pod or PVC identity is incomplete")
    return {
        "podUid": pod_uid,
        "podRevision": pod_revision,
        "currentRevision": current_revision,
        "updateRevision": update_revision,
        "waitingReason": waiting_reason,
        "podImage": str(pod_image),
        "pvcUid": pvc_uid,
        "volumeName": volume_name,
    }


def wait_for_replacement(evidence: dict[str, str], timeout_seconds: int) -> dict[str, str]:
    deadline = time.monotonic() + timeout_seconds
    last = "replacement pod not observed"
    while time.monotonic() < deadline:
        pod_result = run(["get", "pod", POD, "-n", NAMESPACE, "-o", "json"])
        if pod_result.returncode != 0:
            last = (pod_result.stderr or pod_result.stdout).strip()[-500:]
            time.sleep(5)
            continue
        try:
            pod = json.loads(pod_result.stdout)
        except json.JSONDecodeError as error:
            raise RunbookError("Malformed Kubernetes JSON for replacement pod") from error
        pvc = get_resource("pvc", PVC)
        pod_uid = pod.get("metadata", {}).get("uid")
        revision = pod.get("metadata", {}).get("labels", {}).get(
            "controller-revision-hash"
        )
        status = (pod.get("status", {}).get("containerStatuses") or [{}])[0]
        ready = status.get("ready") is True
        phase = pod.get("status", {}).get("phase")
        pvc_preserved = (
            pvc.get("metadata", {}).get("uid") == evidence["pvcUid"]
            and pvc.get("spec", {}).get("volumeName") == evidence["volumeName"]
            and pvc.get("status", {}).get("phase") == "Bound"
        )
        last = (
            f"uid={pod_uid} revision={revision} phase={phase} "
            f"ready={ready} pvcPreserved={pvc_preserved}"
        )
        if (
            pod_uid != evidence["podUid"]
            and revision == evidence["updateRevision"]
            and phase == "Running"
            and ready
            and pvc_preserved
        ):
            return {
                "replacementPodUid": str(pod_uid),
                "revision": str(revision),
                "pvcUid": evidence["pvcUid"],
                "volumeName": evidence["volumeName"],
            }
        time.sleep(5)
    raise RunbookError(f"Replacement pod did not become ready: {last}")


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    try:
        if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("Runbook ID mismatch")
        if os.getenv("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
            raise RunbookError("Confirmation phrase mismatch")
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
        evidence = preflight(parameters)
        dry_run = run(
            ["delete", "pod", POD, "-n", NAMESPACE, "--dry-run=server", "-o", "name"]
        )
        require(dry_run, "pod delete server dry-run")
        delete_pod_with_uid(evidence["podUid"])
        verification = wait_for_replacement(evidence, 900)
        emit(
            "COMPLETED",
            correlation_id,
            "Stale Bitcoin pod replaced at desired revision",
            evidence=evidence,
            verification=verification,
        )
        return 0
    except (json.JSONDecodeError, RunbookError, subprocess.TimeoutExpired) as error:
        emit("FAILED", correlation_id, str(error))
        return 10


if __name__ == "__main__":
    sys.exit(main())