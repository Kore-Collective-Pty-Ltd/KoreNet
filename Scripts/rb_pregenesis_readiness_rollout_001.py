#!/usr/bin/env python3
"""RB-PREGENESIS-READINESS-ROLLOUT-001: isolated, Argo-safe readiness rollout.

Image 20260429-live1 predates the CheckResult evidence invariant and the genesis-blocker
gate, and asserts ReadyForGenesis on a schedule. The umbrella Application is pinned to a
commit SHA rather than a branch, so a chart change cannot reach it; a manual scale-down was
reverted by self-heal within minutes. This runbook adds one Argo ignore rule for the
readiness container image, rolls only that container to an immutable digest, restores
serving replicas from the current hold, and reverts image, replicas and Argo settings on any
failure. It never moves money and changes no other workload.
"""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scale_instruction_gate import (  # noqa: E402
    ScaleInstructionError,
    assert_target_allowed,
    load_instruction,
)

RUNBOOK_ID = "RB-PREGENESIS-READINESS-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
ARGO_NAMESPACE = "argocd"
ARGO_APPLICATION = "korenet-akskoreneet"
ARGO_RESOURCE = "applications.argoproj.io"
NAMESPACE = "korenet"
DEPLOYMENT = "korenet-akskoreneet-pre-genesis-readiness"
CONTAINER = "pre-genesis-readiness"
MAX_REPLICAS = 4
STABILIZATION_SECONDS = 20
IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/korenet/pre-genesis-readiness@sha256:[a-f0-9]{64}$"
)
REVISION_RE = re.compile(r"^[a-f0-9]{40}$")
IGNORE_EXPRESSION = (
    ".spec.template.spec.containers[] | "
    f'select(.name == "{CONTAINER}").image'
)
IGNORE_IDENTITY = {
    "group": "apps",
    "kind": "Deployment",
    "name": DEPLOYMENT,
    "namespace": NAMESPACE,
}


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "pregenesis.readiness.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": False,
                **extra,
            },
            indent=2,
        )
    )


def run(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def kubectl_command(*args: str) -> list[str]:
    command = ["kubectl"]
    context = os.environ.get("KORENET_KUBE_CONTEXT", "").strip()
    if context:
        command.extend(["--context", context])
    command.extend(args)
    return command


def get_json(resource: str, name: str, namespace: str) -> dict[str, Any]:
    result = run(kubectl_command("get", resource, name, "-n", namespace, "-o", "json"))
    if result.returncode != 0:
        raise RuntimeError(
            f"Unable to read {namespace}/{resource}/{name}: {result.stderr[-1500:]}"
        )
    body = json.loads(result.stdout)
    if not isinstance(body, dict):
        raise RuntimeError(f"Invalid JSON body for {namespace}/{resource}/{name}")
    return body


def deployment_image(deployment: dict[str, Any]) -> str:
    containers = (
        deployment.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers", [])
    )
    for container in containers:
        if container.get("name") == CONTAINER:
            image = container.get("image")
            if isinstance(image, str) and image:
                return image
    raise RuntimeError(f"Container {CONTAINER} not found in deployment/{DEPLOYMENT}")


def desired_argo_settings(application: dict[str, Any]) -> tuple[list[Any], list[str]]:
    spec = application.get("spec", {})
    ignores = copy.deepcopy(spec.get("ignoreDifferences") or [])
    if not isinstance(ignores, list):
        raise RuntimeError("Argo spec.ignoreDifferences must be an array")

    match = None
    for rule in ignores:
        if isinstance(rule, dict) and all(
            rule.get(key) == value for key, value in IGNORE_IDENTITY.items()
        ):
            match = rule
            break
    if match is None:
        match = {**IGNORE_IDENTITY, "jqPathExpressions": []}
        ignores.append(match)
    expressions = match.get("jqPathExpressions") or []
    if not isinstance(expressions, list):
        raise RuntimeError("Readiness Argo jqPathExpressions must be an array")
    if IGNORE_EXPRESSION not in expressions:
        expressions.append(IGNORE_EXPRESSION)
    match["jqPathExpressions"] = expressions

    sync_policy = spec.get("syncPolicy") or {}
    options = copy.deepcopy(sync_policy.get("syncOptions") or [])
    if not isinstance(options, list):
        raise RuntimeError("Argo spec.syncPolicy.syncOptions must be an array")
    if "RespectIgnoreDifferences=true" not in options:
        options.append("RespectIgnoreDifferences=true")
    return ignores, options


def patch_argo(ignore_differences: Any, sync_options: Any) -> None:
    payload = {
        "spec": {
            "ignoreDifferences": ignore_differences,
            "syncPolicy": {"syncOptions": sync_options},
        }
    }
    result = run(
        kubectl_command(
            "patch",
            ARGO_RESOURCE,
            ARGO_APPLICATION,
            "-n",
            ARGO_NAMESPACE,
            "--type=merge",
            "-p",
            json.dumps(payload, separators=(",", ":")),
        )
    )
    if result.returncode != 0:
        raise RuntimeError(f"Argo patch failed: {result.stderr[-1500:]}")


def set_image(image: str) -> None:
    result = run(
        kubectl_command(
            "set",
            "image",
            f"deployment/{DEPLOYMENT}",
            f"{CONTAINER}={image}",
            "-n",
            NAMESPACE,
        )
    )
    if result.returncode != 0:
        raise RuntimeError(f"Image update failed: {result.stderr[-1500:]}")


def scale(replicas: int) -> None:
    result = run(
        kubectl_command(
            "scale", f"deployment/{DEPLOYMENT}", f"--replicas={replicas}", "-n", NAMESPACE
        )
    )
    if result.returncode != 0:
        raise RuntimeError(f"Scale to {replicas} failed: {result.stderr[-1500:]}")


def wait_ready(image: str, expected: int, timeout_seconds: int = 300) -> dict[str, int]:
    deadline = time.monotonic() + timeout_seconds
    last: dict[str, int] = {}
    while time.monotonic() < deadline:
        body = get_json("deployment", DEPLOYMENT, NAMESPACE)
        if deployment_image(body) != image:
            raise RuntimeError("Deployment image changed during rollout")
        status = body.get("status", {})
        last = {
            "desired": expected,
            "updated": int(status.get("updatedReplicas") or 0),
            "ready": int(status.get("readyReplicas") or 0),
            "available": int(status.get("availableReplicas") or 0),
            "generation": int(body.get("metadata", {}).get("generation") or 0),
            "observedGeneration": int(status.get("observedGeneration") or 0),
        }
        if (
            last["updated"] == expected
            and last["ready"] == expected
            and last["available"] == expected
            and last["observedGeneration"] >= last["generation"]
        ):
            return last
        time.sleep(2)
    raise RuntimeError(f"Deployment readiness timed out: {last}")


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
    except json.JSONDecodeError as exc:
        emit("REJECTED", correlation_id, f"Invalid parameters JSON: {exc}")
        return 4
    if not isinstance(parameters, dict):
        emit("REJECTED", correlation_id, "parameters must be an object")
        return 4

    image = parameters.get("image")
    expected_current_image = parameters.get("expectedCurrentImage")
    expected_argo_revision = parameters.get("expectedArgoRevision")
    execute = parameters.get("execute") is True
    target_replicas = parameters.get("targetReplicas", 1)
    if not isinstance(image, str) or not IMAGE_RE.fullmatch(image):
        emit(
            "REJECTED",
            correlation_id,
            "image must be an immutable pre-genesis-readiness ACR digest",
        )
        return 5
    if not isinstance(expected_current_image, str) or not expected_current_image:
        emit("REJECTED", correlation_id, "expectedCurrentImage is required")
        return 5
    if not isinstance(expected_argo_revision, str) or not REVISION_RE.fullmatch(
        expected_argo_revision
    ):
        emit("REJECTED", correlation_id, "expectedArgoRevision must be a 40-char SHA")
        return 5
    if not isinstance(parameters.get("executionIntentObject"), dict):
        emit("REJECTED", correlation_id, "executionIntentObject is required")
        return 5
    if (
        isinstance(target_replicas, bool)
        or not isinstance(target_replicas, int)
        or not 1 <= target_replicas <= MAX_REPLICAS
    ):
        emit(
            "REJECTED",
            correlation_id,
            f"targetReplicas must be an integer between 1 and {MAX_REPLICAS}",
        )
        return 5

    try:
        application = get_json(ARGO_RESOURCE, ARGO_APPLICATION, ARGO_NAMESPACE)
        deployment = get_json("deployment", DEPLOYMENT, NAMESPACE)
        current_image = deployment_image(deployment)
        current_replicas = int(deployment.get("spec", {}).get("replicas") or 0)
        current_revision = (
            application.get("spec", {}).get("source", {}).get("targetRevision")
        )
        if current_image != expected_current_image:
            raise RuntimeError(
                f"Current image mismatch: expected {expected_current_image}, found {current_image}"
            )
        if current_revision != expected_argo_revision:
            raise RuntimeError(
                f"Argo revision mismatch: expected {expected_argo_revision}, found {current_revision}"
            )
        desired_ignores, desired_options = desired_argo_settings(application)
    except Exception as exc:
        emit("REJECTED", correlation_id, str(exc))
        return 6

    # Owner directive (SCRIPTS remediation): scale-down (target < current)
    # carries no implicit authority — it requires an authenticated human
    # instruction artifact at config/scale-control/instructions/<id>.json
    # with action "scale-down" covering this deployment. Scale-up/recovery
    # (target >= current) and Argo self-heal restore need no instruction.
    scale_instruction = None
    if execute and 1 <= target_replicas < current_replicas:
        try:
            scale_instruction = load_instruction(parameters.get("instructionId"))
            if scale_instruction["action"] != "scale-down":
                raise ScaleInstructionError(
                    f"instruction action {scale_instruction['action']!r} "
                    "does not authorise 'scale-down'"
                )
            assert_target_allowed(
                scale_instruction,
                kind="deployment",
                namespace=NAMESPACE,
                name=DEPLOYMENT,
                replicas=target_replicas,
            )
        except ScaleInstructionError as exc:
            emit("REJECTED", correlation_id, f"scale-control instruction refused: {exc}")
            return 5

    plan = {
        "application": f"{ARGO_NAMESPACE}/{ARGO_APPLICATION}",
        "deployment": f"{NAMESPACE}/{DEPLOYMENT}",
        "previousImage": current_image,
        "targetImage": image,
        "previousReplicas": current_replicas,
        "targetReplicas": target_replicas,
        "argoRevision": current_revision,
        "scope": "readiness container image and replica count only",
    }
    if not execute:
        emit(
            "COMPLETED",
            correlation_id,
            "Pre-genesis readiness rollout dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    original_spec = application.get("spec", {})
    original_ignores = copy.deepcopy(original_spec.get("ignoreDifferences"))
    original_options = copy.deepcopy(
        (original_spec.get("syncPolicy") or {}).get("syncOptions")
    )
    argo_patched = False
    image_changed = False
    scaled = False
    try:
        patch_argo(desired_ignores, desired_options)
        argo_patched = True
        set_image(image)
        image_changed = True
        if current_replicas != target_replicas:
            scale(target_replicas)
            scaled = True
        readiness = wait_ready(image, target_replicas)
        time.sleep(STABILIZATION_SECONDS)
        stabilized = get_json("deployment", DEPLOYMENT, NAMESPACE)
        if deployment_image(stabilized) != image:
            raise RuntimeError("Argo stabilization check detected image reversion")
    except Exception as exc:
        rollback: list[str] = []
        if scaled:
            try:
                scale(current_replicas)
                rollback.append(f"replicas-restored:{current_replicas}")
            except Exception as rollback_exc:
                rollback.append(f"scale-rollback-failed:{rollback_exc}")
        if image_changed:
            try:
                set_image(current_image)
                if current_replicas > 0:
                    wait_ready(current_image, current_replicas)
                rollback.append("deployment-image-restored")
            except Exception as rollback_exc:
                rollback.append(f"deployment-rollback-failed:{rollback_exc}")
        if argo_patched:
            try:
                patch_argo(original_ignores, original_options)
                rollback.append("argo-settings-restored")
            except Exception as rollback_exc:
                rollback.append(f"argo-rollback-failed:{rollback_exc}")
        emit("FAILED", correlation_id, str(exc), rollback=rollback, plan=plan)
        return 7

    emit(
        "COMPLETED",
        correlation_id,
        "Pre-genesis readiness rollout completed",
        mode="EXECUTE",
        scaleInstructionId=(
            scale_instruction["instructionId"] if scale_instruction else None
        ),
        plan=plan,
        readiness=readiness,
        stabilization="passed",
        verdictVerificationRequired=(
            "Deployment health does not prove the verdict changed. Confirm new rows in "
            "readiness_core.readiness_runs classify NotReady and that Passed check results "
            "carry a non-empty evidence_json."
        ),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
