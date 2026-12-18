#!/usr/bin/env python3
"""Repair Bob The Builder's indexed Teams bot configuration and stale ingress."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any

import yaml

RUNBOOK_ID = "RB-BOB-TEAMS-TWOWAY-REPAIR-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EXPECTED_ACTION = "REPAIR_BOB_TEAMS_TWOWAY_CONVERSATION"

DEPLOYMENT_NAMESPACE = "default"
DEPLOYMENT_NAME = "korenet-korenet-msteams"
CONTAINER_NAME = "korenet-msteams"
SECRET_NAMESPACE = "default"
SECRET_NAME = "korenet-secrets"
SECRET_KEY = "bot-secret-bob-the-builder"
STALE_INGRESS_NAMESPACE = "korenet"
STALE_INGRESS_NAME = "korenet-akskoreneet-korenet-msteams"
EXPECTED_HOST = "msteams.korenet.cloud"
HEALTH_URL = "https://msteams.korenet.cloud/health/ready"

BOB_NAME = "BobTheBuilder"
BOB_APP_ID = "8c8a3bd1-bb93-45a6-a495-380783e62b49"

# The slot is supplied per execution and signed into the approval envelope.
# There is deliberately no default: the previous hardcoded 13 targeted a slot
# that does not exist on the deployment, so the patch would have created a new
# registration while reporting a repair.
MIN_BOT_SLOT_INDEX = 0
MAX_BOT_SLOT_INDEX = 999


def bob_env_names(slot: int) -> tuple[str, str, str]:
    return (
        f"BotAgents__{slot}__Name",
        f"BotAgents__{slot}__AppId",
        f"BotAgents__{slot}__AppPassword",
    )


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "bob.teams.twoway.repair",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": True,
                "risk": "HIGH",
                **extra,
            },
            sort_keys=True,
        )
    )


def fail(correlation_id: str, reason: str, code: int, **extra: object) -> int:
    emit("REJECTED", correlation_id, reason, **extra)
    return code


def parse_parameters() -> dict[str, Any]:
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid parameters JSON: {exc}") from exc
    if not isinstance(parameters, dict):
        raise ValueError("Parameters must be a JSON object")
    return parameters


def validate_parameters(parameters: dict[str, Any]) -> str | None:
    if set(parameters) != {"execute", "executionIntentObject", "botSlotIndex"}:
        return (
            "Only execute, executionIntentObject and botSlotIndex parameters "
            "are allowed"
        )
    if type(parameters.get("execute")) is not bool:
        return "execute must be a boolean"
    slot = parameters.get("botSlotIndex")
    if isinstance(slot, bool) or type(slot) is not int:
        return "botSlotIndex must be an integer"
    if not MIN_BOT_SLOT_INDEX <= slot <= MAX_BOT_SLOT_INDEX:
        return (
            f"botSlotIndex must be between {MIN_BOT_SLOT_INDEX} "
            f"and {MAX_BOT_SLOT_INDEX}"
        )

    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        return "executionIntentObject is required"
    if intent.get("runbookId") != RUNBOOK_ID:
        return "executionIntentObject.runbookId mismatch"
    if intent.get("requestedAction") != EXPECTED_ACTION:
        return "executionIntentObject.requestedAction mismatch"
    if intent.get("movesMoney") is not False:
        return "executionIntentObject.movesMoney must be false"
    if intent.get("setsCustomerVisible") is not True:
        return "executionIntentObject.setsCustomerVisible must be true"
    return None


def validate_correlation_id(correlation_id: str) -> bool:
    try:
        parsed = uuid.UUID(correlation_id)
    except (ValueError, AttributeError):
        return False
    return parsed.version == 4 and str(parsed) == correlation_id.lower()


def run_kubectl(
    args: list[str],
    *,
    input_text: str | None = None,
    allow_not_found: bool = False,
) -> str | None:
    try:
        completed = subprocess.run(
            ["kubectl", *args],
            input=input_text,
            text=True,
            capture_output=True,
            check=False,
            timeout=180,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"kubectl invocation failed: {type(exc).__name__}") from exc

    if completed.returncode == 0:
        return completed.stdout
    combined = f"{completed.stdout}\n{completed.stderr}"
    if allow_not_found and "not found" in combined.lower():
        return None
    detail = completed.stderr.strip().replace("\n", " ")[:500]
    raise RuntimeError(
        f"kubectl {args[0] if args else 'command'} failed with exit "
        f"{completed.returncode}: {detail}"
    )


def verify_secret_key_exists() -> None:
    presence = run_kubectl(
        [
            "get",
            "secret",
            SECRET_NAME,
            "--namespace",
            SECRET_NAMESPACE,
            "--output",
            f'go-template={{{{if index .data "{SECRET_KEY}"}}}}present{{{{end}}}}',
        ]
    )
    if presence is None or presence.strip() != "present":
        raise RuntimeError("Required Bob bot Secret key is absent")


def parse_deployment(payload: str) -> dict[str, Any]:
    try:
        deployment = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Deployment capture is not valid JSON") from exc
    if not isinstance(deployment, dict):
        raise RuntimeError("Deployment capture is not a JSON object")
    metadata = deployment.get("metadata", {})
    if metadata.get("name") != DEPLOYMENT_NAME or metadata.get("namespace") != DEPLOYMENT_NAMESPACE:
        raise RuntimeError("Deployment capture identity mismatch")
    return deployment


def capture_deployment() -> tuple[str, dict[str, Any]]:
    payload = run_kubectl(
        [
            "get",
            "deployment",
            DEPLOYMENT_NAME,
            "--namespace",
            DEPLOYMENT_NAMESPACE,
            "--output",
            "json",
        ]
    )
    if payload is None:
        raise RuntimeError("Deployment capture unexpectedly returned no content")
    return payload, parse_deployment(payload)


def capture_stale_ingress() -> str | None:
    payload = run_kubectl(
        [
            "get",
            "ingress",
            STALE_INGRESS_NAME,
            "--namespace",
            STALE_INGRESS_NAMESPACE,
            "--output",
            "yaml",
        ],
        allow_not_found=True,
    )
    if payload is None:
        return None
    try:
        ingress = yaml.safe_load(payload)
    except yaml.YAMLError as exc:
        raise RuntimeError("Stale ingress capture is not valid YAML") from exc
    if not isinstance(ingress, dict):
        raise RuntimeError("Stale ingress capture is not a YAML object")
    metadata = ingress.get("metadata", {})
    if (
        metadata.get("name") != STALE_INGRESS_NAME
        or metadata.get("namespace") != STALE_INGRESS_NAMESPACE
    ):
        raise RuntimeError("Stale ingress capture identity mismatch")
    rules = ingress.get("spec", {}).get("rules", [])
    hosts = {rule.get("host") for rule in rules if isinstance(rule, dict)}
    if EXPECTED_HOST not in hosts:
        raise RuntimeError("Exact stale ingress does not contain the expected Teams host")
    return payload


def container_environment(deployment: dict[str, Any]) -> dict[str, dict[str, Any]]:
    containers = (
        deployment.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers", [])
    )
    matches = [item for item in containers if item.get("name") == CONTAINER_NAME]
    if len(matches) != 1:
        raise RuntimeError("Expected exactly one target Teams container")
    environment = matches[0].get("env", [])
    if not isinstance(environment, list):
        raise RuntimeError("Target Teams container environment is malformed")
    return {
        item["name"]: item
        for item in environment
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    }


def bob_configuration_is_repaired(deployment: dict[str, Any], slot: int) -> bool:
    name_env, app_id_env, password_env = bob_env_names(slot)
    environment = container_environment(deployment)
    name = environment.get(name_env, {})
    app_id = environment.get(app_id_env, {})
    password = environment.get(password_env, {})
    secret_ref = password.get("valueFrom", {}).get("secretKeyRef", {})
    return (
        name.get("value") == BOB_NAME
        and "valueFrom" not in name
        and app_id.get("value") == BOB_APP_ID
        and "valueFrom" not in app_id
        and "value" not in password
        and secret_ref.get("name") == SECRET_NAME
        and secret_ref.get("key") == SECRET_KEY
    )


def json_patch(deployment: dict[str, Any], slot: int) -> list[dict[str, Any]]:
    name_env, app_id_env, password_env = bob_env_names(slot)
    containers = deployment["spec"]["template"]["spec"]["containers"]
    container_index = next(
        (index for index, item in enumerate(containers) if item.get("name") == CONTAINER_NAME),
        None,
    )
    if container_index is None:
        raise RuntimeError("Target Teams container is missing")
    environment = containers[container_index].get("env")
    if not isinstance(environment, list):
        raise RuntimeError("Target Teams container environment is malformed")

    desired = {
        name_env: {"name": name_env, "value": BOB_NAME},
        app_id_env: {"name": app_id_env, "value": BOB_APP_ID},
        password_env: {
            "name": password_env,
            "valueFrom": {
                "secretKeyRef": {"name": SECRET_NAME, "key": SECRET_KEY}
            },
        },
    }
    operations: list[dict[str, Any]] = []
    base_path = f"/spec/template/spec/containers/{container_index}/env"
    indices = {
        item.get("name"): index
        for index, item in enumerate(environment)
        if isinstance(item, dict)
    }
    for name, value in desired.items():
        if name in indices:
            operations.append(
                {"op": "replace", "path": f"{base_path}/{indices[name]}", "value": value}
            )
        else:
            operations.append({"op": "add", "path": f"{base_path}/-", "value": value})
    return operations


def apply_bob_patch(deployment: dict[str, Any], slot: int) -> None:
    run_kubectl(
        [
            "patch",
            "deployment",
            DEPLOYMENT_NAME,
            "--namespace",
            DEPLOYMENT_NAMESPACE,
            "--type",
            "json",
            "--patch",
            json.dumps(json_patch(deployment, slot), separators=(",", ":")),
        ]
    )


def wait_for_rollout() -> None:
    run_kubectl(
        [
            "rollout",
            "status",
            f"deployment/{DEPLOYMENT_NAME}",
            "--namespace",
            DEPLOYMENT_NAMESPACE,
            "--timeout=300s",
        ]
    )


def health_ready() -> bool:
    request = urllib.request.Request(
        HEALTH_URL,
        method="GET",
        headers={"Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status == 200
    except Exception:
        return False


def delete_stale_ingress() -> None:
    run_kubectl(
        [
            "delete",
            "ingress",
            STALE_INGRESS_NAME,
            "--namespace",
            STALE_INGRESS_NAMESPACE,
        ]
    )


def stale_ingress_is_absent() -> bool:
    return (
        run_kubectl(
            [
                "get",
                "ingress",
                STALE_INGRESS_NAME,
                "--namespace",
                STALE_INGRESS_NAMESPACE,
                "--output",
                "name",
            ],
            allow_not_found=True,
        )
        is None
    )


def restore_deployment(deployment_payload: str) -> None:
    deployment = parse_deployment(deployment_payload)
    metadata = deployment["metadata"]
    for key in (
        "managedFields",
        "resourceVersion",
        "uid",
        "creationTimestamp",
        "generation",
        "selfLink",
    ):
        metadata.pop(key, None)
    metadata.pop("ownerReferences", None)
    deployment.pop("status", None)
    run_kubectl(
        ["replace", "--filename", "-"],
        input_text=json.dumps(deployment, separators=(",", ":")),
    )


def recover(
    deployment_mutated: bool,
    deployment_payload: str,
    ingress_deleted: bool,
    ingress_yaml: str | None,
) -> list[str]:
    recovery_errors: list[str] = []
    if deployment_mutated:
        try:
            restore_deployment(deployment_payload)
            wait_for_rollout()
        except Exception as exc:
            recovery_errors.append(f"deployment rollback failed: {exc}")
    if ingress_deleted and ingress_yaml is not None:
        try:
            run_kubectl(["apply", "--filename", "-"], input_text=ingress_yaml)
        except Exception as exc:
            recovery_errors.append(f"ingress restore failed: {exc}")
    return recovery_errors


def sha256_text(value: str | None) -> str | None:
    if value is None:
        return None
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def execute_repair(correlation_id: str, execute: bool, slot: int) -> int:
    verify_secret_key_exists()
    deployment_payload, deployment = capture_deployment()
    ingress_yaml = capture_stale_ingress()
    already_repaired = bob_configuration_is_repaired(deployment, slot)
    ingress_present = ingress_yaml is not None
    evidence = {
        "deployment": f"{DEPLOYMENT_NAMESPACE}/{DEPLOYMENT_NAME}",
        "container": CONTAINER_NAME,
        "staleIngress": f"{STALE_INGRESS_NAMESPACE}/{STALE_INGRESS_NAME}",
        "healthUrl": HEALTH_URL,
        "deploymentSnapshotSha256": sha256_text(deployment_payload),
        "staleIngressSnapshotSha256": sha256_text(ingress_yaml),
        "alreadyRepaired": already_repaired,
        "staleIngressPresent": ingress_present,
        "botSlotIndex": slot,
    }

    if not execute:
        emit(
            "DRY_RUN",
            correlation_id,
            "Pre-mutation validation and resource capture completed; no changes made",
            **evidence,
        )
        return 0

    deployment_mutated = False
    ingress_deleted = False
    try:
        if not already_repaired:
            deployment_mutated = True
            apply_bob_patch(deployment, slot)
            wait_for_rollout()
            _, deployment = capture_deployment()
            if not bob_configuration_is_repaired(deployment, slot):
                raise RuntimeError("Bob app configuration verification failed after rollout")

        if not health_ready():
            raise RuntimeError("Teams readiness endpoint did not return HTTP 200")

        if ingress_present:
            delete_stale_ingress()
            ingress_deleted = True
            if not stale_ingress_is_absent():
                raise RuntimeError("Exact stale ingress still exists after deletion")
            if not health_ready():
                raise RuntimeError("Teams readiness endpoint failed after stale ingress deletion")
    except Exception as exc:
        recovery_errors = recover(
            deployment_mutated,
            deployment_payload,
            ingress_deleted,
            ingress_yaml,
        )
        emit(
            "FAILED",
            correlation_id,
            "Bob Teams two-way repair failed; recovery attempted",
            error=str(exc),
            deploymentRollbackAttempted=deployment_mutated,
            staleIngressRestoreAttempted=ingress_deleted,
            recoveryErrors=recovery_errors,
            **evidence,
        )
        return 10 if not recovery_errors else 11

    emit(
        "COMPLETED",
        correlation_id,
        "Bob Teams two-way conversation repair is healthy and stale ingress is absent",
        deploymentPatched=deployment_mutated,
        staleIngressDeleted=ingress_deleted,
        idempotentNoOp=already_repaired and not ingress_present,
        bobAppId=BOB_APP_ID,
        **evidence,
    )
    return 0


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if not validate_correlation_id(correlation_id):
        return fail(correlation_id, "A canonical UUID v4 correlationId is required", 2)
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        return fail(correlation_id, "Runbook ID mismatch", 3)
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        return fail(correlation_id, "Confirmation phrase mismatch", 4)
    try:
        parameters = parse_parameters()
    except ValueError as exc:
        return fail(correlation_id, str(exc), 5)
    parameter_error = validate_parameters(parameters)
    if parameter_error:
        return fail(correlation_id, parameter_error, 6)

    try:
        return execute_repair(
            correlation_id, parameters["execute"], parameters["botSlotIndex"]
        )
    except Exception as exc:
        emit("FAILED", correlation_id, "Pre-mutation validation failed", error=str(exc))
        return 7


if __name__ == "__main__":
    raise SystemExit(main())