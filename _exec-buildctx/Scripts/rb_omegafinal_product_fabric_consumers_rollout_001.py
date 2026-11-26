#!/usr/bin/env python3
"""Wire the immutable OmegaFinal product fabric into its declared consumers."""

from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-OMEGAFINAL-PRODUCT-FABRIC-CONSUMERS-ROLLOUT-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "default"
CONFIG_MAP = "omegafinal-product-fabric-v1"
CONTRACT_KEY = "omegafinal_product_fabric.v1.json"
VOLUME_NAME = "omegafinal-product-fabric"
MOUNT_PATH = f"/etc/korenet/product-fabric/{CONTRACT_KEY}"
TARGETS = (
    ("deployment", "crm-portal", "crm-portal"),
    ("statefulset", "ncd-portal", "ncd-portal"),
    ("deployment", "koretradex-platform", "koretradex-platform"),
)


class RunbookError(RuntimeError):
    """Fail-closed consumer wiring error."""


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=660)


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "omegafinal.product_fabric.consumers.rollout",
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


def get_json(kind: str, name: str) -> dict[str, Any]:
    result = run(["kubectl", "-n", NAMESPACE, "get", kind, name, "-o", "json"])
    if result.returncode != 0:
        raise RunbookError(
            f"unable to read {kind}/{name}: {(result.stderr or result.stdout)[-2000:]}"
        )
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError(f"{kind}/{name} returned malformed JSON") from error
    if not isinstance(value, dict):
        raise RunbookError(f"{kind}/{name} response must be an object")
    return value


def desired_patch(container: str) -> dict[str, Any]:
    return {
        "spec": {
            "template": {
                "spec": {
                    "containers": [
                        {
                            "name": container,
                            "env": [
                                {
                                    "name": "KORENET_OMEGAFINAL_PRODUCT_FABRIC_PATH",
                                    "value": MOUNT_PATH,
                                }
                            ],
                            "volumeMounts": [
                                {
                                    "name": VOLUME_NAME,
                                    "mountPath": MOUNT_PATH,
                                    "subPath": CONTRACT_KEY,
                                    "readOnly": True,
                                }
                            ],
                        }
                    ],
                    "volumes": [
                        {
                            "name": VOLUME_NAME,
                            "configMap": {
                                "name": CONFIG_MAP,
                                "items": [{"key": CONTRACT_KEY, "path": CONTRACT_KEY}],
                            },
                        }
                    ],
                }
            }
        }
    }


def is_wired(resource: dict[str, Any], container_name: str) -> bool:
    pod = resource.get("spec", {}).get("template", {}).get("spec", {})
    containers = {
        item.get("name"): item
        for item in pod.get("containers", [])
        if isinstance(item, dict)
    }
    container = containers.get(container_name, {})
    env = {item.get("name"): item.get("value") for item in container.get("env", [])}
    mounts = {item.get("name"): item for item in container.get("volumeMounts", [])}
    volumes = {item.get("name"): item for item in pod.get("volumes", [])}
    mount = mounts.get(VOLUME_NAME, {})
    config = volumes.get(VOLUME_NAME, {}).get("configMap", {})
    return (
        env.get("KORENET_OMEGAFINAL_PRODUCT_FABRIC_PATH") == MOUNT_PATH
        and mount.get("mountPath") == MOUNT_PATH
        and mount.get("subPath") == CONTRACT_KEY
        and mount.get("readOnly") is True
        and config.get("name") == CONFIG_MAP
        and config.get("items") == [{"key": CONTRACT_KEY, "path": CONTRACT_KEY}]
    )


def patch_resource(kind: str, name: str, container: str, dry_run: bool) -> None:
    args = [
        "kubectl",
        "-n",
        NAMESPACE,
        "patch",
        kind,
        name,
        "--type=strategic",
        "--patch",
        json.dumps(desired_patch(container), separators=(",", ":")),
    ]
    if dry_run:
        args.extend(["--dry-run=server", "-o", "name"])
    result = run(args)
    if result.returncode != 0:
        mode = "server-side dry-run" if dry_run else "patch"
        raise RunbookError(
            f"{mode} failed for {kind}/{name}: {(result.stderr or result.stdout)[-2000:]}"
        )


def rollout(kind: str, name: str) -> None:
    result = run(
        [
            "kubectl",
            "-n",
            NAMESPACE,
            "rollout",
            "status",
            f"{kind}/{name}",
            "--timeout=600s",
        ]
    )
    if result.returncode != 0:
        raise RunbookError(
            f"rollout failed for {kind}/{name}: {(result.stderr or result.stdout)[-2000:]}"
        )


def restore_template(kind: str, name: str, template: dict[str, Any]) -> None:
    patch = [{"op": "replace", "path": "/spec/template", "value": template}]
    result = run(
        [
            "kubectl",
            "-n",
            NAMESPACE,
            "patch",
            kind,
            name,
            "--type=json",
            "--patch",
            json.dumps(patch, separators=(",", ":")),
        ]
    )
    if result.returncode != 0:
        raise RunbookError(
            f"rollback patch failed for {kind}/{name}: {(result.stderr or result.stdout)[-2000:]}"
        )
    rollout(kind, name)


def verify_configmap(contract_sha256: str) -> None:
    config = get_json("configmap", CONFIG_MAP)
    if config.get("immutable") is not True:
        raise RunbookError("product-fabric ConfigMap must be immutable")
    observed = (
        config.get("metadata", {})
        .get("annotations", {})
        .get("korenet.io/contract-sha256")
    )
    if observed != contract_sha256:
        raise RunbookError("product-fabric ConfigMap digest does not match approval")


def execute(parameters: dict[str, Any], correlation_id: str) -> int:
    contract_sha256 = parameters.get("contractSha256")
    if not isinstance(contract_sha256, str) or len(contract_sha256) != 64:
        raise RunbookError("contractSha256 must be a lowercase SHA-256 digest")
    if any(character not in "0123456789abcdef" for character in contract_sha256):
        raise RunbookError("contractSha256 must be a lowercase SHA-256 digest")
    intent = parameters.get("executionIntentObject")
    if intent != {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "WIRE_OMEGAFINAL_PRODUCT_FABRIC_CONSUMERS",
        "movesMoney": False,
        "setsCustomerVisible": True,
    }:
        raise RunbookError("executionIntentObject mismatch")

    verify_configmap(contract_sha256)
    snapshots: dict[tuple[str, str], dict[str, Any]] = {}
    pending: list[tuple[str, str, str]] = []
    for kind, name, container in TARGETS:
        resource = get_json(kind, name)
        snapshots[(kind, name)] = resource["spec"]["template"]
        if not is_wired(resource, container):
            patch_resource(kind, name, container, True)
            pending.append((kind, name, container))

    if not pending:
        emit(
            "COMPLETED",
            correlation_id,
            "all consumers already wired",
            mode="IDEMPOTENT",
        )
        return 0
    if parameters.get("execute") is not True:
        emit(
            "COMPLETED",
            correlation_id,
            "all consumer server-side dry-runs passed",
            mode="DRY_RUN",
            targets=[f"{kind}/{name}" for kind, name, _ in pending],
        )
        return 0

    mutated: list[tuple[str, str]] = []
    try:
        for kind, name, container in pending:
            patch_resource(kind, name, container, False)
            mutated.append((kind, name))
            rollout(kind, name)
            if not is_wired(get_json(kind, name), container):
                raise RunbookError(
                    f"post-rollout wiring verification failed for {kind}/{name}"
                )
    except Exception as error:
        rollback_errors: list[str] = []
        for kind, name in reversed(mutated):
            try:
                restore_template(kind, name, snapshots[(kind, name)])
            except RunbookError as rollback_error:
                rollback_errors.append(str(rollback_error))
        if rollback_errors:
            raise RunbookError(
                f"consumer wiring failed and rollback failed: {'; '.join(rollback_errors)}"
            ) from error
        raise

    emit(
        "COMPLETED",
        correlation_id,
        "all product-fabric consumers wired and ready",
        mode="APPLIED",
        targets=[f"{kind}/{name}" for kind, name, _ in pending],
    )
    return 0


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    try:
        if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("runbookId mismatch")
        if os.environ.get("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
            raise RunbookError("confirmation phrase mismatch")
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        if not isinstance(parameters, dict):
            raise RunbookError("parameters must be a JSON object")
        return execute(parameters, correlation_id)
    except (KeyError, OSError, ValueError, RunbookError) as error:
        emit("FAILED", correlation_id, str(error))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
