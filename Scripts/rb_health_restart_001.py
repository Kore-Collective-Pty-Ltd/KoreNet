#!/usr/bin/env python3
"""Pin and recreate the stale Bitcoin StatefulSet pod without replacing its PVC."""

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
DESIRED_IMAGE = (
    "korenetsacr.azurecr.io/korebtc-node@"
    "sha256:a05685718d8606fc62b107f434d22fe9c2de7c0dd285e1b65fb2a5d6d77133a9"
)
SERVICE_ACCOUNT_ROOT = Path("/var/run/secrets/kubernetes.io/serviceaccount")
KUBERNETES_API = f"https://kubernetes.default.svc/api/v1/namespaces/{NAMESPACE}/pods/{POD}"
STATEFULSET_API = (
    f"https://kubernetes.default.svc/apis/apps/v1/namespaces/{NAMESPACE}/"
    f"statefulsets/{STATEFULSET}"
)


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


def patch_statefulset(resource_version: str, image: str, strategy: str) -> None:
    token = (SERVICE_ACCOUNT_ROOT / "token").read_text(encoding="utf-8").strip()
    if not token:
        raise RunbookError("Kubernetes service-account token is empty")
    request = urllib.request.Request(
        STATEFULSET_API,
        data=json.dumps(
            {
                "metadata": {"resourceVersion": resource_version},
                "spec": {
                    "updateStrategy": {
                        "type": strategy,
                        "rollingUpdate": (
                            None if strategy == "OnDelete" else {"partition": 0}
                        ),
                    },
                    "template": {
                        "spec": {
                            "containers": [{"name": "bitcoin-node", "image": image}]
                        }
                    },
                },
            },
            separators=(",", ":"),
        ).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/strategic-merge-patch+json",
        },
        method="PATCH",
    )
    context = ssl.create_default_context(cafile=str(SERVICE_ACCOUNT_ROOT / "ca.crt"))
    try:
        with urllib.request.urlopen(request, context=context, timeout=30) as response:
            if response.status != 200:
                raise RunbookError(
                    f"Kubernetes StatefulSet patch returned HTTP {response.status}"
                )
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[-1000:]
        raise RunbookError(
            f"Resource-version-bound StatefulSet patch failed: HTTP {error.code}: {detail}"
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
    resource_version = statefulset.get("metadata", {}).get("resourceVersion")
    statefulset_image = (
        statefulset.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers", [{}])[0]
        .get("image")
    )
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
    recoverable_failure = waiting_reason in {
        "CreateContainerConfigError",
        "CrashLoopBackOff",
    }
    if not recoverable_failure:
        raise RunbookError("Pod is not in a recognized stale-image failure state")
    legacy_image_recovery = (
        statefulset_image == LEGACY_IMAGE and pod_image == LEGACY_IMAGE
    )
    post_release_revision_recovery = (
        statefulset_image == DESIRED_IMAGE
        and pod_image == DESIRED_IMAGE
        and update_revision
        and pod_revision != update_revision
    )
    if not (legacy_image_recovery or post_release_revision_recovery):
        raise RunbookError("Pod is not in a recognized Bitcoin recovery state")
    if pvc.get("status", {}).get("phase") != "Bound":
        raise RunbookError("Bitcoin PVC is not Bound")
    pod_uid = pod.get("metadata", {}).get("uid")
    pvc_uid = pvc.get("metadata", {}).get("uid")
    volume_name = pvc.get("spec", {}).get("volumeName")
    if not all(
        isinstance(value, str) and value
        for value in (resource_version, pod_uid, pod_revision, pvc_uid, volume_name)
    ):
        raise RunbookError("Pod or PVC identity is incomplete")
    return {
        "resourceVersion": resource_version,
        "podUid": pod_uid,
        "podRevision": pod_revision,
        "updateRevision": str(update_revision or ""),
        "waitingReason": waiting_reason,
        "podImage": str(pod_image),
        "pvcUid": pvc_uid,
        "volumeName": volume_name,
    }


def wait_for_desired_revision(
    pod_revision: str, timeout_seconds: int
) -> dict[str, str]:
    deadline = time.monotonic() + timeout_seconds
    last = "desired StatefulSet revision not observed"
    while time.monotonic() < deadline:
        statefulset = get_resource("statefulset", STATEFULSET)
        image = (
            statefulset.get("spec", {})
            .get("template", {})
            .get("spec", {})
            .get("containers", [{}])[0]
            .get("image")
        )
        strategy = statefulset.get("spec", {}).get("updateStrategy", {}).get("type")
        revision = statefulset.get("status", {}).get("updateRevision")
        resource_version = statefulset.get("metadata", {}).get("resourceVersion")
        last = f"image={image} strategy={strategy} revision={revision}"
        if (
            image == DESIRED_IMAGE
            and strategy == "OnDelete"
            and revision
            and revision != pod_revision
            and resource_version
        ):
            return {
                "updateRevision": str(revision),
                "resourceVersion": str(resource_version),
            }
        time.sleep(2)
    raise RunbookError(f"Desired StatefulSet revision did not appear: {last}")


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


def restore_rolling_update() -> None:
    statefulset = get_resource("statefulset", STATEFULSET)
    resource_version = str(statefulset.get("metadata", {}).get("resourceVersion", ""))
    image = str(
        statefulset.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers", [{}])[0]
        .get("image", "")
    )
    if not resource_version or not image:
        raise RunbookError(
            "Cannot restore StatefulSet strategy without current identity"
        )
    patch_statefulset(resource_version, image, "RollingUpdate")


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    strategy_changed = False
    try:
        if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("Runbook ID mismatch")
        if os.getenv("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
            raise RunbookError("Confirmation phrase mismatch")
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
        evidence = preflight(parameters)
        patch_statefulset(evidence["resourceVersion"], DESIRED_IMAGE, "OnDelete")
        strategy_changed = True
        desired = wait_for_desired_revision(evidence["podRevision"], 60)
        evidence.update(desired)
        dry_run = run(
            ["delete", "pod", POD, "-n", NAMESPACE, "--dry-run=server", "-o", "name"]
        )
        require(dry_run, "pod delete server dry-run")
        delete_pod_with_uid(evidence["podUid"])
        verification = wait_for_replacement(evidence, 900)
        restore_rolling_update()
        strategy_changed = False
        emit(
            "COMPLETED",
            correlation_id,
            "Bitcoin image pinned and stale pod replaced at desired revision",
            evidence=evidence,
            verification=verification,
        )
        return 0
    except (json.JSONDecodeError, RunbookError, subprocess.TimeoutExpired) as error:
        if strategy_changed:
            try:
                restore_rolling_update()
            except (RunbookError, subprocess.TimeoutExpired) as restore_error:
                error = RunbookError(
                    f"{error}; strategy restore failed: {restore_error}"
                )
        emit("FAILED", correlation_id, str(error))
        return 10


if __name__ == "__main__":
    sys.exit(main())
