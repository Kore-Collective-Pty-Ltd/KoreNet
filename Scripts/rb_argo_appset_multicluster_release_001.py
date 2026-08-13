#!/usr/bin/env python3
"""Governed immutable Argo ApplicationSet release with automatic repin."""

from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "RELEASE_KORENET_UMBRELLA_IMMUTABLE_SHA"
APPSET_NAMESPACE = "argocd"
APPSET_NAME = "korenet-umbrella-multicluster"
APPLICATION_NAME = "korenet-akskoreneet"
WORKLOAD_NAMESPACE = "korenet"
TARGET_REVISION = "27feddec4e319b936519937423c4aa19ae269832"
ROLLBACK_REVISION = "c2fdc85a64448c5942573acfba03e5d0b973d2f2"


def run(args: list[str], timeout: int = 900) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def detail(result: subprocess.CompletedProcess[str]) -> str:
    return (result.stderr or result.stdout or "").strip()[-3000:]


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "argocd.appset.immutable_release",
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


def appset_patch(revision: str) -> str:
    return json.dumps(
        {
            "spec": {
                "template": {
                    "spec": {
                        "source": {"targetRevision": revision},
                        "ignoreDifferences": [
                            {
                                "group": "",
                                "kind": "Secret",
                                "name": "korenet-secrets",
                                "namespace": WORKLOAD_NAMESPACE,
                                "jsonPointers": ["/data"],
                            }
                        ],
                        "syncPolicy": {
                            "automated": {"prune": False, "selfHeal": True},
                            "syncOptions": [
                                "CreateNamespace=true",
                                "ServerSideApply=true",
                                "PrunePropagationPolicy=foreground",
                                "Force=true",
                                "RespectIgnoreDifferences=true",
                            ],
                        },
                    }
                }
            }
        },
        separators=(",", ":"),
    )


def patch_revision(revision: str, *, dry_run: bool = False) -> None:
    args = [
        "kubectl",
        "patch",
        "applicationset",
        APPSET_NAME,
        "-n",
        APPSET_NAMESPACE,
        "--type=merge",
        "--patch",
        appset_patch(revision),
    ]
    if dry_run:
        args.extend(["--dry-run=server", "-o", "name"])
    result = run(args)
    if result.returncode != 0:
        raise RuntimeError(f"ApplicationSet patch failed: {detail(result)}")


def refresh_application() -> None:
    result = run(
        [
            "kubectl",
            "annotate",
            "application",
            APPLICATION_NAME,
            "-n",
            APPSET_NAMESPACE,
            "argocd.argoproj.io/refresh=hard",
            "--overwrite",
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"Application refresh failed: {detail(result)}")


def application_state() -> dict[str, Any]:
    result = run(
        [
            "kubectl",
            "get",
            "application",
            APPLICATION_NAME,
            "-n",
            APPSET_NAMESPACE,
            "-o",
            "json",
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"Application state unreadable: {detail(result)}")
    return json.loads(result.stdout)


def namespace_health() -> dict[str, int]:
    deployments = run(
        [
            "kubectl",
            "get",
            "deployments",
            "-n",
            WORKLOAD_NAMESPACE,
            "-o",
            "custom-columns=NAME:.metadata.name,DESIRED:.spec.replicas,AVAILABLE:.status.availableReplicas",
            "--no-headers",
        ]
    )
    pods = run(
        [
            "kubectl",
            "get",
            "pods",
            "-n",
            WORKLOAD_NAMESPACE,
            "-o",
            "custom-columns=NAME:.metadata.name,PHASE:.status.phase",
            "--no-headers",
        ]
    )
    if deployments.returncode != 0 or pods.returncode != 0:
        raise RuntimeError(
            f"Namespace health unreadable: {detail(deployments) or detail(pods)}"
        )
    deployment_rows = [line.split() for line in deployments.stdout.splitlines() if line]
    pod_rows = [line.split() for line in pods.stdout.splitlines() if line]
    if any(len(row) != 3 for row in deployment_rows):
        raise RuntimeError("Namespace health deployment output malformed")
    if any(len(row) != 2 for row in pod_rows):
        raise RuntimeError("Namespace health pod output malformed")
    try:
        unavailable = sum(
            1
            for _, desired, available in deployment_rows
            if (0 if available == "<none>" else int(available)) < int(desired)
        )
    except ValueError as exc:
        raise RuntimeError("Namespace health deployment output malformed") from exc
    non_running = sum(
        1 for _, phase in pod_rows if phase not in {"Running", "Succeeded"}
    )
    return {
        "deployments": len(deployment_rows),
        "pods": len(pod_rows),
        "unavailableDeployments": unavailable,
        "nonRunningPods": non_running,
    }


def wait_for_release(revision: str, timeout_seconds: int) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        app = application_state()
        status = app.get("status", {})
        operation = status.get("operationState", {})
        resources = status.get("resources", [])
        health = namespace_health()
        last = {
            "revision": status.get("sync", {}).get("revision"),
            "health": status.get("health", {}).get("status"),
            "operationPhase": operation.get("phase"),
            "degradedResources": sum(
                1
                for resource in resources
                if resource.get("health", {}).get("status") in {"Degraded", "Missing"}
            ),
            **health,
        }
        if (
            last["revision"] == revision
            and last["health"] == "Healthy"
            and last["operationPhase"] == "Succeeded"
            and last["degradedResources"] == 0
            and last["unavailableDeployments"] == 0
            and last["nonRunningPods"] == 0
        ):
            return last
        time.sleep(10)
    raise RuntimeError(f"Release health gate timed out: {json.dumps(last)}")


def validate_parameters(parameters: dict[str, Any]) -> tuple[bool, int]:
    if parameters.get("targetRevision") != TARGET_REVISION:
        raise RuntimeError("targetRevision does not match the validated immutable SHA")
    if parameters.get("rollbackRevision") != ROLLBACK_REVISION:
        raise RuntimeError("rollbackRevision does not match the live recovery pin")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise RuntimeError("executionIntentObject is required")
    if intent.get("runbookId") != RUNBOOK_ID:
        raise RuntimeError("executionIntentObject.runbookId mismatch")
    if intent.get("requestedAction") != REQUESTED_ACTION:
        raise RuntimeError(
            f"executionIntentObject.requestedAction must be {REQUESTED_ACTION}"
        )
    timeout_seconds = int(parameters.get("timeoutSeconds", 1200))
    if timeout_seconds < 300 or timeout_seconds > 1800:
        raise RuntimeError("timeoutSeconds must be between 300 and 1800")
    return parameters.get("execute") is True, timeout_seconds


def execute(parameters: dict[str, Any], correlation_id: str) -> int:
    execute_requested, timeout_seconds = validate_parameters(parameters)
    patch_revision(TARGET_REVISION, dry_run=True)
    baseline = namespace_health()
    if baseline["unavailableDeployments"] or baseline["nonRunningPods"]:
        raise RuntimeError(f"Pre-release namespace is not healthy: {baseline}")
    plan = {
        "applicationSet": f"{APPSET_NAMESPACE}/{APPSET_NAME}",
        "application": f"{APPSET_NAMESPACE}/{APPLICATION_NAME}",
        "targetRevision": TARGET_REVISION,
        "rollbackRevision": ROLLBACK_REVISION,
        "prune": False,
        "baseline": baseline,
    }
    if not execute_requested:
        emit(
            "COMPLETED",
            correlation_id,
            "Argo release dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    mutated = False
    try:
        patch_revision(TARGET_REVISION)
        mutated = True
        refresh_application()
        verification = wait_for_release(TARGET_REVISION, timeout_seconds)
    except Exception as exc:
        rollback: dict[str, object] = {"attempted": mutated}
        if mutated:
            try:
                patch_revision(ROLLBACK_REVISION)
                refresh_application()
                rollback["verification"] = wait_for_release(
                    ROLLBACK_REVISION, timeout_seconds
                )
            except Exception as rollback_exc:
                rollback["error"] = str(rollback_exc)
        emit(
            "FAILED",
            correlation_id,
            "Argo immutable release failed; recovery repin attempted",
            error=str(exc),
            plan=plan,
            rollback=rollback,
        )
        raise RuntimeError(f"Argo release failed: {exc}; rollback={rollback}") from exc

    emit(
        "COMPLETED",
        correlation_id,
        "Argo immutable release completed",
        mode="EXECUTE",
        plan=plan,
        verification=verification,
    )
    return 0


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        return execute(parameters, correlation_id)
    except (json.JSONDecodeError, RuntimeError, ValueError) as exc:
        emit("FAILED", correlation_id, str(exc))
        return 4


if __name__ == "__main__":
    raise SystemExit(main())
