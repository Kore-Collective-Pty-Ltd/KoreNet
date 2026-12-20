#!/usr/bin/env python3
"""Health-gated fixed-target rollout dispatcher for RB-GOLIVE-ROLLOUT-<SERVICE>.

Generic governed rollout path minted by mcp-golive-server proposeRolloutRunbook.
Implements the executor KORENET_* env-var contract:

  KORENET_RUNBOOK_ID            must match ^RB-GOLIVE-ROLLOUT-[A-Z0-9-]+$
  KORENET_CORRELATION_ID        echoed into every emitted event
  KORENET_CONFIRMATION_PHRASE   must equal CONFIRM RUNBOOK EXECUTION: <runbookId>
  KORENET_RUNBOOK_PARAMETERS    JSON object: service, namespace, image,
                                healthTimeoutSeconds, autoRollbackOnFailure,
                                execute (bool), container (optional)

Posture: fail-closed, dry-run unless parameters.execute is true, constrained
targets (namespace allowlist, korenetsacr image allowlist), auto-rollback on
any verification failure. Never prints secret values.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID_PATTERN = re.compile(r"^RB-GOLIVE-ROLLOUT-([A-Z0-9][A-Z0-9-]*[A-Z0-9])$")
IMAGE_PATTERN = re.compile(
    r"^korenetsacr\.azurecr\.io/[a-z0-9][a-z0-9/_-]*(?::[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}|@sha256:[a-f0-9]{64})$"
)
NAMESPACE_ALLOWLIST = {"default", "korenet"}
NAME_PATTERN = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$")

ALLOWED_PARAMS = {
    "service",
    "namespace",
    "image",
    "container",
    "healthTimeoutSeconds",
    "autoRollbackOnFailure",
    "execute",
    "dryRun",
    "executionIntentObject",
    "timeoutSeconds",
}


class RunbookError(RuntimeError):
    pass


def emit(status: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "golive.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": os.getenv("KORENET_RUNBOOK_ID", ""),
                "correlationId": os.getenv("KORENET_CORRELATION_ID", ""),
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": True,
                **extra,
            },
            indent=2,
        ),
        flush=True,
    )


def run_kubectl(*args: str, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["kubectl", *args],
        text=True,
        capture_output=True,
        check=False,
        timeout=timeout,
    )


def fail_out(reason: str, **extra: object) -> int:
    emit("FAILED", reason, **extra)
    return 1


def load_context() -> tuple[str, dict[str, Any]]:
    runbook_id = os.getenv("KORENET_RUNBOOK_ID", "").strip()
    match = RUNBOOK_ID_PATTERN.fullmatch(runbook_id)
    if not match:
        raise RunbookError(
            f"runbookId {runbook_id!r} does not match RB-GOLIVE-ROLLOUT-<SERVICE>"
        )
    expected_phrase = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
    if os.getenv("KORENET_CONFIRMATION_PHRASE", "") != expected_phrase:
        raise RunbookError("confirmation phrase mismatch")
    try:
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("invalid parameters JSON") from error
    if not isinstance(parameters, dict):
        raise RunbookError("parameters must be an object")
    unexpected = set(parameters) - ALLOWED_PARAMS
    if unexpected:
        raise RunbookError(f"unexpected parameters: {sorted(unexpected)}")
    return runbook_id, parameters


def validate_targets(
    parameters: dict[str, Any]
) -> tuple[str, str, str, str, int, bool]:
    service = str(parameters.get("service") or "").strip().lower()
    if not service or not NAME_PATTERN.fullmatch(service):
        raise RunbookError("service must be a valid kubernetes lowercase name")
    namespace = str(parameters.get("namespace") or "default").strip().lower()
    if namespace not in NAMESPACE_ALLOWLIST:
        raise RunbookError(
            f"namespace {namespace!r} not in allowlist {sorted(NAMESPACE_ALLOWLIST)}"
        )
    container = str(parameters.get("container") or "").strip().lower() or service
    if not NAME_PATTERN.fullmatch(container):
        raise RunbookError("container must be a valid kubernetes lowercase name")
    image = str(parameters.get("image") or "").strip()
    if not image or not IMAGE_PATTERN.fullmatch(image):
        raise RunbookError(
            "image must be a korenetsacr.azurecr.io reference (tag or sha256 digest)"
        )
    timeout_raw = parameters.get("healthTimeoutSeconds", 180)
    if (
        not isinstance(timeout_raw, int)
        or isinstance(timeout_raw, bool)
        or not 30 <= timeout_raw <= 1200
    ):
        raise RunbookError("healthTimeoutSeconds must be an integer 30..1200")
    auto_rollback = parameters.get("autoRollbackOnFailure", True)
    if not isinstance(auto_rollback, bool):
        raise RunbookError("autoRollbackOnFailure must be a boolean")
    return service, namespace, container, image, timeout_raw, auto_rollback


def deployment_name_for(namespace: str, service: str) -> str:
    # golive proposals target the deployment named after the service.
    return service


def validate_intent(runbook_id: str, parameters: dict[str, Any]) -> None:
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise RunbookError("executionIntentObject must be an object")
    if intent.get("runbookId") != runbook_id:
        raise RunbookError("executionIntentObject.runbookId mismatch")
    if intent.get("movesMoney") is not False:
        raise RunbookError("executionIntentObject.movesMoney must be false")
    if intent.get("setsCustomerVisible") is not True:
        raise RunbookError("executionIntentObject.setsCustomerVisible must be true")
    action = intent.get("requestedAction")
    if not isinstance(action, str) or not action.startswith("ROLLOUT_"):
        raise RunbookError(
            "executionIntentObject.requestedAction must be a ROLLOUT_* action"
        )


def main() -> int:
    try:
        runbook_id, parameters = load_context()
        service, namespace, container, image, health_timeout, auto_rollback = (
            validate_targets(parameters)
        )
        validate_intent(runbook_id, parameters)
    except RunbookError as error:
        return fail_out(str(error))

    execute = parameters.get("execute") is True
    deployment = deployment_name_for(namespace, service)
    plan = {
        "service": service,
        "namespace": namespace,
        "deployment": deployment,
        "container": container,
        "image": image,
        "healthTimeoutSeconds": health_timeout,
        "autoRollbackOnFailure": auto_rollback,
    }

    if not execute:
        emit(
            "COMPLETED",
            "dry run only — pass execute:true to roll",
            mode="DRY_RUN",
            **plan,
        )
        return 0

    image_jsonpath = (
        f'jsonpath={{.spec.template.spec.containers[?(@.name=="{container}")].image}}'
    )

    prior = run_kubectl(
        "-n", namespace, "get", "deployment", deployment, "-o", image_jsonpath
    )
    previous_image = (prior.stdout or "").strip()
    if prior.returncode != 0 or not previous_image:
        return fail_out(
            "could not capture prior image",
            stderrTail=(prior.stderr or prior.stdout or "")[-1500:],
            **plan,
        )

    def rollback() -> str:
        restore = run_kubectl(
            "-n",
            namespace,
            "set",
            "image",
            f"deployment/{deployment}",
            f"{container}={previous_image}",
        )
        wait = run_kubectl(
            "-n",
            namespace,
            "rollout",
            "status",
            f"deployment/{deployment}",
            f"--timeout={health_timeout}s",
            timeout=health_timeout + 60,
        )
        return (
            f"rollbackImage={previous_image} restoreExit={restore.returncode} waitExit={wait.returncode} "
            f"restore={(restore.stderr or restore.stdout or '')[-800:]} "
            f"wait={(wait.stderr or wait.stdout or '')[-800:]}"
        )

    set_image = run_kubectl(
        "-n",
        namespace,
        "set",
        "image",
        f"deployment/{deployment}",
        f"{container}={image}",
    )
    if set_image.returncode != 0:
        return fail_out(
            "kubectl set image failed",
            stderrTail=(set_image.stderr or "")[-1500:],
            previousImage=previous_image,
            **plan,
        )

    rollout = run_kubectl(
        "-n",
        namespace,
        "rollout",
        "status",
        f"deployment/{deployment}",
        f"--timeout={health_timeout}s",
        timeout=health_timeout + 60,
    )
    if rollout.returncode != 0:
        detail = (
            rollback()
            if auto_rollback
            else "autoRollback disabled — manual intervention required"
        )
        return fail_out(
            "rollout did not converge within timeout",
            stderrTail=(rollout.stderr or rollout.stdout or "")[-1500:],
            rollbackDetail=detail,
            previousImage=previous_image,
            **plan,
        )

    verify = run_kubectl(
        "-n", namespace, "get", "deployment", deployment, "-o", image_jsonpath
    )
    live_image = (verify.stdout or "").strip()
    if verify.returncode != 0 or live_image != image:
        detail = (
            rollback()
            if auto_rollback
            else "autoRollback disabled — manual intervention required"
        )
        return fail_out(
            f"post-rollout image mismatch: live={live_image or '<empty>'}",
            rollbackDetail=detail,
            previousImage=previous_image,
            **plan,
        )

    readiness = run_kubectl(
        "-n",
        namespace,
        "get",
        "deployment",
        deployment,
        "-o",
        "jsonpath={.status.readyReplicas}/{.status.replicas}",
    )
    ready_state = (readiness.stdout or "").strip()

    emit(
        "COMPLETED",
        "rollout converged and live image verified",
        mode="EXECUTE",
        liveImage=live_image,
        previousImage=previous_image,
        readyReplicas=ready_state,
        stdoutTail=(rollout.stdout or "")[-1500:],
        **plan,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
