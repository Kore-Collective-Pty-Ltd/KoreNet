#!/usr/bin/env python3
"""Immutable, health-gated rollout for the KoreBank payroll public release surfaces."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

RUNBOOK_ID = "RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
DIGEST = r"@sha256:[a-f0-9]{64}$"


@dataclass(frozen=True)
class Target:
    key: str
    namespace: str
    deployment: str
    container: str
    target_repositories: tuple[str, ...]
    rollback_repositories: tuple[str, ...]
    host: str


TARGETS = (
    Target(
        "kcm1",
        "default",
        "kcm1-frontend",
        "kcm1-frontend",
        ("korenetsacr.azurecr.io/korenet/kcm1-frontend",),
        ("korenetsacr.azurecr.io/korenet/kcm1-frontend",),
        "kcm1.korenet.cloud",
    ),
    Target(
        "korebank",
        "default",
        "banking-portal",
        "banking-portal",
        (
            "korenetsacr.azurecr.io/banking-portal",
            "korenetsacr.azurecr.io/korebank-portal",
        ),
        (
            "korenetsacr.azurecr.io/banking-portal",
            "korenetsacr.azurecr.io/korebank-portal",
        ),
        "korebank.korenet.cloud",
    ),
    Target(
        "compliance",
        "default",
        "compliance-dashboard",
        "compliance-dashboard",
        ("korenetsacr.azurecr.io/compliance-dashboard",),
        ("korenetsacr.azurecr.io/compliance-dashboard",),
        "compliance.korenet.cloud",
    ),
    Target(
        "treasury",
        "default",
        "treasury-dashboard",
        "treasury-dashboard",
        ("korenetsacr.azurecr.io/treasury-dashboard",),
        ("korenetsacr.azurecr.io/treasury-dashboard",),
        "treasury.korenet.cloud",
    ),
    Target(
        "kma",
        "korenet",
        "kma",
        "kma",
        ("korenetsacr.azurecr.io/kma",),
        (
            "korenetsacr.azurecr.io/kma",
            "korenetsacr.azurecr.io/admin-portal",
        ),
        "kma.korenet.cloud",
    ),
    Target(
        "settlements",
        "korenet",
        "settlements-dashboard",
        "settlements-dashboard",
        (
            "korenetsacr.azurecr.io/settlements-dashboard",
            "korenetsacr.azurecr.io/korenet-api",
        ),
        (
            "korenetsacr.azurecr.io/settlements-dashboard",
            "korenetsacr.azurecr.io/korenet-api",
        ),
        "settlements.korenet.cloud",
    ),
    Target(
        "uma",
        "korenet",
        "uma",
        "uma",
        ("korenetsacr.azurecr.io/uma",),
        ("korenetsacr.azurecr.io/uma",),
        "uma.korenet.cloud",
    ),
)
TARGET_BY_KEY = {target.key: target for target in TARGETS}


class RunbookError(RuntimeError):
    pass


Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]
HttpProbe = Callable[[str], int]


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "korebank.payroll.release.rollout",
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
        ),
        flush=True,
    )


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    timeout = 660 if "rollout" in args else 120
    return subprocess.run(
        ["kubectl", *args], capture_output=True, text=True, timeout=timeout, check=False
    )


def require(result: subprocess.CompletedProcess[str], operation: str) -> str:
    if result.returncode != 0:
        raise RunbookError(
            f"{operation} failed: {(result.stderr or result.stdout)[-2000:]}"
        )
    return result.stdout


def kubectl_json(runner: Runner, args: list[str]) -> dict[str, Any]:
    output = require(runner(args), "kubectl JSON query")
    try:
        return json.loads(output)
    except json.JSONDecodeError as error:
        raise RunbookError("kubectl returned malformed JSON") from error


def approved_image(repositories: tuple[str, ...], image: object) -> bool:
    return isinstance(image, str) and any(
        re.fullmatch(re.escape(repository) + DIGEST, image)
        for repository in repositories
    )


def validate_parameters(
    parameters: dict[str, Any],
) -> tuple[dict[str, str], dict[str, str]]:
    allowed = {
        "images",
        "rollbackImages",
        "sourceCommit",
        "rollbackOnFailure",
        "execute",
        "executionIntentObject",
    }
    unexpected = set(parameters) - allowed
    if unexpected:
        raise RunbookError(f"unsupported parameters: {sorted(unexpected)}")
    if type(parameters.get("execute", False)) is not bool:
        raise RunbookError("execute must be a boolean")
    images = parameters.get("images")
    rollback = parameters.get("rollbackImages")
    if not isinstance(images, dict) or set(images) != set(TARGET_BY_KEY):
        raise RunbookError("images must contain exactly the fixed release target keys")
    if not isinstance(rollback, dict) or set(rollback) != set(TARGET_BY_KEY):
        raise RunbookError(
            "rollbackImages must contain exactly the fixed release target keys"
        )
    for key, target in TARGET_BY_KEY.items():
        if not approved_image(target.target_repositories, images[key]):
            raise RunbookError(f"images.{key} is not an approved immutable digest")
        if not approved_image(target.rollback_repositories, rollback[key]):
            raise RunbookError(
                f"rollbackImages.{key} is not an approved immutable digest"
            )
    if parameters.get("rollbackOnFailure") is not True:
        raise RunbookError("rollbackOnFailure must be true")
    if not re.fullmatch(r"[a-f0-9]{40}", str(parameters.get("sourceCommit") or "")):
        raise RunbookError("sourceCommit must be a 40-character lowercase hex commit")
    intent = parameters.get("executionIntentObject")
    if (
        not isinstance(intent, dict)
        or intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != "ROLLOUT_KOREBANK_PAYROLL_RELEASE_SURFACES"
        or intent.get("movesMoney") is not False
        or intent.get("setsCustomerVisible") is not True
    ):
        raise RunbookError("matching non-financial executionIntentObject is required")
    return (
        {key: str(value) for key, value in images.items()},
        {key: str(value) for key, value in rollback.items()},
    )


def deployment(runner: Runner, target: Target) -> dict[str, Any]:
    return kubectl_json(
        runner,
        ["-n", target.namespace, "get", "deployment", target.deployment, "-o", "json"],
    )


def deployment_image(document: dict[str, Any], target: Target) -> str:
    containers = (
        document.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers", [])
    )
    for container in containers:
        if container.get("name") == target.container:
            return str(container.get("image") or "")
    raise RunbookError(f"target container is missing: {target.key}")


def require_fully_ready(document: dict[str, Any], target: Target) -> int:
    desired = document.get("spec", {}).get("replicas")
    status = document.get("status", {})
    metadata = document.get("metadata", {})
    generation = metadata.get("generation")
    observed = status.get("observedGeneration")
    if (
        type(desired) is not int
        or desired < 1
        or metadata.get("deletionTimestamp")
        or type(generation) is not int
        or generation < 1
        or type(observed) is not int
        or observed < generation
        or any(
            type(status.get(field)) is not int or status[field] != desired
            for field in (
                "replicas",
                "updatedReplicas",
                "readyReplicas",
                "availableReplicas",
            )
        )
        or status.get("unavailableReplicas", 0) != 0
    ):
        raise RunbookError(
            f"deployment is not fully ready: {target.namespace}/{target.deployment}"
        )
    return desired


def selector(document: dict[str, Any]) -> str:
    labels = document.get("spec", {}).get("selector", {}).get("matchLabels", {})
    if not labels:
        raise RunbookError("deployment selector is empty")
    return ",".join(f"{key}={value}" for key, value in sorted(labels.items()))


def ready_pod_attests(runner: Runner, target: Target, rollback_image: str) -> bool:
    document = deployment(runner, target)
    expected_count = require_fully_ready(document, target)
    deployment_uid = document.get("metadata", {}).get("uid")
    if not deployment_uid:
        return False
    replica_sets = kubectl_json(
        runner, ["-n", target.namespace, "get", "replicasets", "-o", "json"]
    )
    owned_replica_sets = {
        item.get("metadata", {}).get("uid")
        for item in replica_sets.get("items", [])
        if item.get("metadata", {}).get("uid")
        and any(
            owner.get("controller") is True
            and owner.get("apiVersion") == "apps/v1"
            and owner.get("kind") == "Deployment"
            and owner.get("uid") == deployment_uid
            for owner in item.get("metadata", {}).get("ownerReferences", [])
        )
    }
    pods = kubectl_json(
        runner,
        [
            "-n",
            target.namespace,
            "get",
            "pods",
            "-l",
            selector(document),
            "-o",
            "json",
        ],
    )
    items = pods.get("items", [])
    if not isinstance(items, list) or len(items) != expected_count:
        return False
    seen_uids = set()
    for pod in items:
        metadata = pod.get("metadata", {})
        uid = metadata.get("uid")
        if not uid or uid in seen_uids or metadata.get("deletionTimestamp"):
            return False
        seen_uids.add(uid)
        if not any(
            owner.get("controller") is True
            and owner.get("apiVersion") == "apps/v1"
            and owner.get("kind") == "ReplicaSet"
            and owner.get("uid") in owned_replica_sets
            for owner in metadata.get("ownerReferences", [])
        ):
            return False
        ready = any(
            condition.get("type") == "Ready" and condition.get("status") == "True"
            for condition in pod.get("status", {}).get("conditions", [])
        )
        if not ready or pod.get("status", {}).get("phase") != "Running":
            return False
        statuses = [
            status
            for status in pod.get("status", {}).get("containerStatuses", [])
            if status.get("name") == target.container
        ]
        if len(statuses) != 1:
            return False
        status = statuses[0]
        image_id = str(status.get("imageID") or "").removeprefix("docker-pullable://")
        if status.get("ready") is not True or image_id != rollback_image:
            return False
    return True


def set_image(runner: Runner, target: Target, image: str, *, dry_run: bool) -> None:
    args = [
        "-n",
        target.namespace,
        "set",
        "image",
        f"deployment/{target.deployment}",
        f"{target.container}={image}",
    ]
    if dry_run:
        args.extend(["--dry-run=server", "-o", "name"])
    require(runner(args), f"set image {target.namespace}/{target.deployment}")


def wait_rollout(runner: Runner, target: Target) -> None:
    require(
        runner(
            [
                "-n",
                target.namespace,
                "rollout",
                "status",
                f"deployment/{target.deployment}",
                "--timeout=600s",
            ]
        ),
        f"rollout {target.namespace}/{target.deployment}",
    )


def public_status(host: str) -> int:
    request = urllib.request.Request(f"https://{host}/", method="GET")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except urllib.error.URLError as error:
        raise RunbookError(
            f"public route {host} is unreachable: {error.reason}"
        ) from error


def rollout(
    images: dict[str, str],
    rollback: dict[str, str],
    *,
    execute: bool,
    runner: Runner = run,
    probe: HttpProbe = public_status,
) -> dict[str, Any]:
    evidence = []
    for target in TARGETS:
        document = deployment(runner, target)
        ready = require_fully_ready(document, target)
        no_op = images[target.key] == rollback[target.key]
        if no_op and deployment_image(document, target) != images[target.key]:
            raise RunbookError(
                f"no-op target is not the current deployment image: {target.key}"
            )
        if not ready_pod_attests(runner, target, rollback[target.key]):
            raise RunbookError(
                f"rollback image is not attested by the complete owned Ready pod set: {target.key}"
            )
        set_image(runner, target, images[target.key], dry_run=True)
        status = probe(target.host)
        if status >= 500:
            raise RunbookError(
                f"public route is unhealthy before rollout: {target.host} HTTP {status}"
            )
        evidence.append(
            {
                "target": target.key,
                "ready": ready,
                "httpStatus": status,
                "noOp": no_op,
            }
        )
    if not execute:
        return {"mode": "DRY_RUN", "evidence": evidence}

    changed: list[Target] = []
    try:
        for target in TARGETS:
            if images[target.key] == rollback[target.key]:
                continue
            set_image(runner, target, images[target.key], dry_run=False)
            changed.append(target)
            wait_rollout(runner, target)
            observed = deployment(runner, target)
            require_fully_ready(observed, target)
            if deployment_image(observed, target) != images[target.key]:
                raise RunbookError(f"target deployment image mismatch: {target.key}")
            if not ready_pod_attests(runner, target, images[target.key]):
                raise RunbookError(
                    f"target image is not attested by the complete owned Ready pod set: {target.key}"
                )
            if probe(target.host) >= 500:
                raise RunbookError(f"public route failed after rollout: {target.host}")
    except Exception as rollout_error:
        recovery_errors: list[str] = []
        for target in reversed(changed):
            try:
                set_image(runner, target, rollback[target.key], dry_run=False)
                wait_rollout(runner, target)
                restored = deployment(runner, target)
                require_fully_ready(restored, target)
                if deployment_image(restored, target) != rollback[target.key]:
                    raise RunbookError("restored deployment image mismatch")
                if not ready_pod_attests(runner, target, rollback[target.key]):
                    raise RunbookError(
                        "restored image is not attested by the complete owned Ready pod set"
                    )
                if probe(target.host) >= 500:
                    raise RunbookError("public route failed after rollback")
            except Exception as recovery_error:
                recovery_errors.append(f"{target.key}: {recovery_error}")
        if recovery_errors:
            raise RunbookError(
                f"rollout failed: {rollout_error}; rollback incomplete: "
                + "; ".join(recovery_errors)
            ) from rollout_error
        raise
    return {"mode": "EXECUTE", "evidence": evidence}


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    try:
        if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("runbook ID mismatch")
        if os.getenv("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
            raise RunbookError("confirmation phrase mismatch")
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
        images, rollback_images = validate_parameters(parameters)
        result = rollout(
            images,
            rollback_images,
            execute=parameters.get("execute") is True,
        )
        emit(
            "COMPLETED",
            correlation_id,
            "KoreBank payroll release rollout completed",
            **result,
        )
        return 0
    except (json.JSONDecodeError, RunbookError) as error:
        emit("FAILED", correlation_id, str(error))
        return 10


if __name__ == "__main__":
    sys.exit(main())
