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
RECOVERY_ACTION = "RECOVER_KORENET_UMBRELLA_RECOVERY_PIN"
APPSET_NAMESPACE = "argocd"
APPSET_NAME = "korenet-umbrella-multicluster"
APPLICATION_NAME = "korenet-akskoreneet"
WORKLOAD_NAMESPACE = "korenet"
TARGET_REVISION = "27feddec4e319b936519937423c4aa19ae269832"
ROLLBACK_REVISION = "c2fdc85a64448c5942573acfba03e5d0b973d2f2"
RECOVERY_CLEANUP_RESOURCES = (
    (
        "deployment",
        "korenet-akskoreneet-kcm1-launch",
        "korenet-akskoreneet:apps/Deployment:korenet/korenet-akskoreneet-kcm1-launch",
    ),
    (
        "deployment",
        "korenet-akskoreneet-teams-approval-integration",
        "korenet-akskoreneet:apps/Deployment:korenet/korenet-akskoreneet-teams-approval-integration",
    ),
    (
        "service",
        "korenet-akskoreneet-kcm1-launch",
        "korenet-akskoreneet:/Service:korenet/korenet-akskoreneet-kcm1-launch",
    ),
    (
        "service",
        "korenet-akskoreneet-teams-approval-integration",
        "korenet-akskoreneet:/Service:korenet/korenet-akskoreneet-teams-approval-integration",
    ),
    (
        "ingress",
        "korenet-akskoreneet-teams-approval-integration",
        "korenet-akskoreneet:networking.k8s.io/Ingress:korenet/korenet-akskoreneet-teams-approval-integration",
    ),
)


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


def application_set_revision() -> str:
    result = run(
        [
            "kubectl",
            "get",
            "applicationset",
            APPSET_NAME,
            "-n",
            APPSET_NAMESPACE,
            "-o",
            "jsonpath={.spec.template.spec.source.targetRevision}",
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"ApplicationSet state unreadable: {detail(result)}")
    revision = result.stdout.strip()
    if not revision:
        raise RuntimeError("ApplicationSet target revision is empty")
    return revision


def recovery_cleanup(*, dry_run: bool = False) -> list[str]:
    deleted: list[str] = []
    for resource, name, expected_tracking_id in RECOVERY_CLEANUP_RESOURCES:
        current = run(
            [
                "kubectl",
                "get",
                resource,
                name,
                "-n",
                WORKLOAD_NAMESPACE,
                "--ignore-not-found",
                "-o",
                "json",
            ]
        )
        if current.returncode != 0:
            raise RuntimeError(f"Recovery cleanup preflight failed: {detail(current)}")
        if not current.stdout.strip():
            continue
        try:
            body = json.loads(current.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Recovery cleanup preflight output malformed") from exc
        tracking_id = (
            body.get("metadata", {})
            .get("annotations", {})
            .get("argocd.argoproj.io/tracking-id")
        )
        if tracking_id != expected_tracking_id:
            raise RuntimeError(
                f"Recovery cleanup refused {resource}/{name}: tracking ID mismatch"
            )
        args = [
            "kubectl",
            "delete",
            resource,
            name,
            "-n",
            WORKLOAD_NAMESPACE,
            "--ignore-not-found",
            "--wait=true",
        ]
        if dry_run:
            args.extend(["--dry-run=server", "-o", "name"])
        result = run(args)
        if result.returncode != 0:
            raise RuntimeError(f"Recovery cleanup failed: {detail(result)}")
        deleted.append(f"{resource}/{name}")
    return deleted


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


def wait_for_recovery(revision: str, timeout_seconds: int) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        app = application_state()
        status = app.get("status", {})
        operation = status.get("operationState", {})
        resources = status.get("resources", [])
        health = namespace_health()
        last = {
            "targetRevision": app.get("spec", {})
            .get("source", {})
            .get("targetRevision"),
            "revision": status.get("sync", {}).get("revision"),
            "operationPhase": operation.get("phase"),
            "degradedWorkloadResources": sum(
                1
                for resource in resources
                if resource.get("namespace") == WORKLOAD_NAMESPACE
                and resource.get("health", {}).get("status") in {"Degraded", "Missing"}
            ),
            **health,
        }
        if (
            last["targetRevision"] == revision
            and last["revision"] == revision
            and last["degradedWorkloadResources"] == 0
            and last["unavailableDeployments"] == 0
            and last["nonRunningPods"] == 0
        ):
            return last
        time.sleep(10)
    raise RuntimeError(f"Recovery health gate timed out: {json.dumps(last)}")


def validate_parameters(parameters: dict[str, Any]) -> tuple[bool, int, str]:
    if parameters.get("targetRevision") != TARGET_REVISION:
        raise RuntimeError("targetRevision does not match the validated immutable SHA")
    if parameters.get("rollbackRevision") != ROLLBACK_REVISION:
        raise RuntimeError("rollbackRevision does not match the live recovery pin")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise RuntimeError("executionIntentObject is required")
    if intent.get("runbookId") != RUNBOOK_ID:
        raise RuntimeError("executionIntentObject.runbookId mismatch")
    requested_action = intent.get("requestedAction")
    if not isinstance(requested_action, str) or requested_action not in {
        REQUESTED_ACTION,
        RECOVERY_ACTION,
    }:
        raise RuntimeError(
            "executionIntentObject.requestedAction must be one of "
            f"{REQUESTED_ACTION}, {RECOVERY_ACTION}"
        )
    timeout_seconds = int(parameters.get("timeoutSeconds", 1200))
    if timeout_seconds < 300 or timeout_seconds > 1800:
        raise RuntimeError("timeoutSeconds must be between 300 and 1800")
    return parameters.get("execute") is True, timeout_seconds, requested_action


def execute_recovery(
    execute_requested: bool, timeout_seconds: int, correlation_id: str
) -> int:
    patch_revision(ROLLBACK_REVISION, dry_run=True)
    cleanup_preflight = recovery_cleanup(dry_run=True)
    current_revision = application_set_revision()
    if current_revision not in {TARGET_REVISION, ROLLBACK_REVISION}:
        raise RuntimeError(
            "ApplicationSet recovery refused from unreviewed revision "
            f"{current_revision}"
        )
    plan = {
        "applicationSet": f"{APPSET_NAMESPACE}/{APPSET_NAME}",
        "application": f"{APPSET_NAMESPACE}/{APPLICATION_NAME}",
        "currentRevision": current_revision,
        "recoveryRevision": ROLLBACK_REVISION,
        "prune": False,
        "cleanup": cleanup_preflight,
    }
    if not execute_requested:
        emit(
            "COMPLETED",
            correlation_id,
            "Argo recovery repin dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    try:
        if current_revision != ROLLBACK_REVISION:
            patch_revision(ROLLBACK_REVISION)
        cleanup = recovery_cleanup()
        refresh_application()
        verification = wait_for_recovery(ROLLBACK_REVISION, timeout_seconds)
    except Exception as exc:
        emit(
            "FAILED",
            correlation_id,
            "Argo recovery repin failed",
            error=str(exc),
            plan=plan,
        )
        raise RuntimeError(f"Argo recovery failed: {exc}") from exc

    emit(
        "COMPLETED",
        correlation_id,
        "Argo recovery repin completed",
        mode="RECOVERY",
        plan=plan,
        cleanup=cleanup,
        verification=verification,
    )
    return 0


def execute(parameters: dict[str, Any], correlation_id: str) -> int:
    execute_requested, timeout_seconds, requested_action = validate_parameters(
        parameters
    )
    if requested_action == RECOVERY_ACTION:
        return execute_recovery(execute_requested, timeout_seconds, correlation_id)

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
                rollback["verification"] = wait_for_recovery(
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
