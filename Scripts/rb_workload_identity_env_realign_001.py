#!/usr/bin/env python3
"""RB-WORKLOAD-IDENTITY-ENV-REALIGN-001 — fail-closed workload identity env repair."""

import hashlib
import json
import os
import re
import subprocess
import sys
import uuid
from typing import Any

RUNBOOK_ID = "RB-WORKLOAD-IDENTITY-ENV-REALIGN-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
CONTEXT = "akskoreneet"
NAMESPACE = "korenet"
TARGET_DEPLOYMENTS = (
    "korenet-akskoreneet-banks",
    "korenet-akskoreneet-korerouter",
    "korenet-akskoreneet-koreone-card-issuance",
)
STALE_ENV_NAMES = {"AZURE_CLIENT_ID", "AZURE_TENANT_ID"}
WI_ANNOTATION = "azure.workload.identity/client-id"
ALLOWED_PARAMETERS = {"expectedDeployments", "executionIntentObject", "execute"}
REQUIRED_INTENT_KEYS = {"runbookId", "requestedAction", "movesMoney"}
REQUIRED_ACTION = "REALIGN_WORKLOAD_IDENTITY_ENVIRONMENT"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
ROLLOUT_TIMEOUT = "300s"


class RunbookError(Exception):
    pass


def emit(severity: str, message: str, **fields: Any) -> None:
    record = {
        "runbookId": RUNBOOK_ID,
        "severity": severity,
        "message": message,
        "correlationId": os.getenv("KORENET_CORRELATION_ID", "unknown"),
        **fields,
    }
    print(json.dumps(record, sort_keys=True))
    sys.stdout.flush()


def load_parameters() -> dict[str, Any]:
    raw = os.getenv("KORENET_RUNBOOK_PARAMETERS")
    if not raw:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is required")
    try:
        parameters = json.loads(raw)
    except json.JSONDecodeError as error:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is malformed JSON") from error
    if not isinstance(parameters, dict):
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    unknown = set(parameters) - ALLOWED_PARAMETERS
    if unknown:
        raise RunbookError("Unexpected parameters: " + ", ".join(sorted(unknown)))
    return parameters


def canonical_sha256(value: Any) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def validate_parameters(
    parameters: dict[str, Any],
) -> dict[str, dict[str, str]]:
    entries = parameters.get("expectedDeployments")
    if not isinstance(entries, list) or not entries:
        raise RunbookError("expectedDeployments must be a non-empty array")
    expected: dict[str, dict[str, str]] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise RunbookError("expectedDeployments entries must be objects")
        if set(entry) != {"name", "uid", "resourceVersion", "templateSha256"}:
            raise RunbookError(
                "expectedDeployments entries must contain exactly name, uid, "
                "resourceVersion and templateSha256"
            )
        name = entry["name"]
        if name in expected:
            raise RunbookError(f"Duplicate expectedDeployments entry for {name}")
        if not isinstance(entry["uid"], str) or not entry["uid"]:
            raise RunbookError(f"{name}: uid must be a non-empty string")
        if not isinstance(entry["resourceVersion"], str) or not entry[
            "resourceVersion"
        ].isdigit():
            raise RunbookError(f"{name}: resourceVersion must be a numeric string")
        if not isinstance(entry["templateSha256"], str) or not HEX64.fullmatch(
            entry["templateSha256"]
        ):
            raise RunbookError(
                f"{name}: templateSha256 must be a lowercase sha256 hex digest"
            )
        expected[name] = entry
    if set(expected) != set(TARGET_DEPLOYMENTS):
        raise RunbookError(
            "expectedDeployments must be exactly the fixed three target deployments"
        )
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or not REQUIRED_INTENT_KEYS.issubset(intent):
        raise RunbookError(
            "executionIntentObject must contain runbookId, requestedAction and movesMoney"
        )
    if intent.get("runbookId") != RUNBOOK_ID:
        raise RunbookError("executionIntentObject runbookId does not match this handler")
    if intent.get("requestedAction") != REQUIRED_ACTION:
        raise RunbookError("executionIntentObject requestedAction does not match")
    for flag in ("movesMoney", "changesSecrets", "changesPermissions"):
        if intent.get(flag) is not False:
            raise RunbookError(f"executionIntentObject {flag} must be false")
    if "execute" in parameters and not isinstance(parameters["execute"], bool):
        raise RunbookError("execute must be a boolean when present")
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    try:
        uuid.UUID(correlation_id)
    except (ValueError, AttributeError) as error:
        raise RunbookError("KORENET_CORRELATION_ID must be a UUID") from error
    return expected


def kubectl(
    arguments: list[str], input_text: str | None = None, check: bool = True
) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        ["kubectl", "--context", CONTEXT, *arguments],
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
        timeout=360,
    )
    if check and completed.returncode != 0:
        raise RunbookError(
            f"kubectl {' '.join(arguments[:3])} failed: {completed.stderr.strip()[:300]}"
        )
    return completed


def get_json(kind: str, name: str) -> dict[str, Any]:
    completed = kubectl(["-n", NAMESPACE, "get", kind, name, "-o", "json"])
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError(f"kubectl returned malformed {kind} JSON") from error
    if not isinstance(result, dict):
        raise RunbookError(f"kubectl returned a non-object {kind}")
    return result


def container_of(deployment: dict[str, Any], name: str) -> dict[str, Any]:
    containers = (
        deployment.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers")
    )
    if not isinstance(containers, list) or len(containers) != 1:
        raise RunbookError(f"{name}: deployment must have exactly one container")
    return containers[0]


def verify_deployment(
    name: str, expected: dict[str, str]
) -> tuple[dict[str, Any], str, str]:
    deployment = get_json("deployment", name)
    metadata = deployment.get("metadata", {})
    if metadata.get("uid") != expected["uid"]:
        raise RunbookError(f"{name}: deployment UID mismatch")
    if str(metadata.get("resourceVersion")) != expected["resourceVersion"]:
        raise RunbookError(f"{name}: deployment resourceVersion mismatch")
    template = deployment.get("spec", {}).get("template")
    if canonical_sha256(template) != expected["templateSha256"]:
        raise RunbookError(f"{name}: spec.template sha256 mismatch")
    container_of(deployment, name)
    pod_spec = deployment["spec"]["template"]["spec"]
    service_account = pod_spec.get("serviceAccountName")
    if service_account is None:
        service_account = "default"
    if not isinstance(service_account, str) or not service_account:
        raise RunbookError(f"{name}: pod template has no usable serviceAccountName")
    account = get_json("serviceaccount", service_account)
    annotations = account.get("metadata", {}).get("annotations") or {}
    client_id = annotations.get(WI_ANNOTATION)
    if not isinstance(client_id, str) or not client_id:
        raise RunbookError(
            f"{name}: service account {service_account} lacks the "
            "azure workload identity client-id annotation"
        )
    try:
        uuid.UUID(client_id)
    except ValueError as error:
        raise RunbookError(
            f"{name}: workload identity client-id annotation is not a UUID"
        ) from error
    return deployment, service_account, client_id


def realigned_env(env: Any) -> tuple[list[dict[str, Any]], int]:
    if env is None:
        return [], 0
    if not isinstance(env, list):
        raise RunbookError("container env must be an array when present")
    kept = [entry for entry in env if entry.get("name") not in STALE_ENV_NAMES]
    return kept, len(env) - len(kept)


def selector_for(deployment: dict[str, Any]) -> str:
    match_labels = (
        deployment.get("spec", {}).get("selector", {}).get("matchLabels") or {}
    )
    if not match_labels:
        raise RunbookError("deployment selector matchLabels missing")
    return ",".join(f"{key}={value}" for key, value in sorted(match_labels.items()))


def verify_pods(deployment: dict[str, Any], name: str, client_id: str) -> int:
    selector = selector_for(deployment)
    completed = kubectl(
        ["-n", NAMESPACE, "get", "pods", "-l", selector, "-o", "json"]
    )
    try:
        pod_list = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError(f"{name}: malformed pod list JSON") from error
    pods = pod_list.get("items") or []
    if not pods:
        raise RunbookError(f"{name}: no replacement pods found for selector")
    verified = 0
    for pod in pods:
        pod_name = pod.get("metadata", {}).get("name", "unknown")
        phase = pod.get("status", {}).get("phase")
        if phase not in {"Running", "Succeeded"}:
            continue
        spec = pod.get("spec", {})
        volumes = spec.get("volumes") or []
        projected = any(
            volume.get("name") == "azure-identity-token"
            and isinstance(volume.get("projected"), dict)
            for volume in volumes
        )
        env_client_ids: list[str] = []
        for container in spec.get("containers") or []:
            for entry in container.get("env") or []:
                if entry.get("name") == "AZURE_CLIENT_ID":
                    env_client_ids.append(str(entry.get("value")))
        if projected and env_client_ids and all(
            value == client_id for value in env_client_ids
        ):
            verified += 1
        elif not env_client_ids:
            raise RunbookError(
                f"{name}: pod {pod_name} does not project the service account "
                "workload identity client id"
            )
        else:
            raise RunbookError(
                f"{name}: pod {pod_name} workload identity projection mismatch"
            )
    if verified == 0:
        raise RunbookError(f"{name}: no running replacement pods verified")
    return verified


def verify_template_env_absent(deployment: dict[str, Any], name: str) -> None:
    container = container_of(deployment, name)
    for entry in container.get("env") or []:
        if entry.get("name") in STALE_ENV_NAMES:
            raise RunbookError(
                f"{name}: explicit {entry.get('name')} override still present "
                "in pod template"
            )


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")

    parameters = load_parameters()
    expected = validate_parameters(parameters)

    captured: dict[str, dict[str, Any]] = {}
    for name in TARGET_DEPLOYMENTS:
        deployment, service_account, client_id = verify_deployment(
            name, expected[name]
        )
        container = container_of(deployment, name)
        original_env = container.get("env")
        new_env, removed = realigned_env(original_env)
        captured[name] = {
            "deployment": deployment,
            "serviceAccount": service_account,
            "clientId": client_id,
            "originalEnv": original_env,
            "originalEnvPresent": "env" in container,
            "newEnv": new_env,
            "removedCount": removed,
        }

    if parameters.get("execute") is not True:
        emit(
            "LOW",
            "Workload identity environment realignment dry-run completed",
            mode="DRY_RUN",
            deployments=[
                {
                    "name": name,
                    "serviceAccount": captured[name]["serviceAccount"],
                    "staleEntriesRemoved": captured[name]["removedCount"],
                    "patchRequired": captured[name]["removedCount"] > 0,
                }
                for name in TARGET_DEPLOYMENTS
            ],
        )
        return 0

    patched: list[str] = []
    try:
        for name in TARGET_DEPLOYMENTS:
            state = captured[name]
            if state["removedCount"] == 0:
                continue
            operations: list[dict[str, Any]] = [
                {"op": "test", "path": "/metadata/uid", "value": expected[name]["uid"]},
                {
                    "op": "test",
                    "path": "/metadata/resourceVersion",
                    "value": expected[name]["resourceVersion"],
                },
            ]
            if state["originalEnvPresent"]:
                operations.append(
                    {
                        "op": "replace",
                        "path": "/spec/template/spec/containers/0/env",
                        "value": state["newEnv"],
                    }
                )
            else:
                raise RunbookError(
                    f"{name}: stale entries reported without an env array"
                )
            kubectl(
                [
                    "-n",
                    NAMESPACE,
                    "patch",
                    "deployment",
                    name,
                    "--type=json",
                    "-p",
                    json.dumps(operations),
                ]
            )
            patched.append(name)

        for name in patched:
            kubectl(
                [
                    "-n",
                    NAMESPACE,
                    "rollout",
                    "status",
                    f"deployment/{name}",
                    f"--timeout={ROLLOUT_TIMEOUT}",
                ]
            )

        pods_verified: dict[str, int] = {}
        for name in TARGET_DEPLOYMENTS:
            live = get_json("deployment", name)
            if live.get("metadata", {}).get("uid") != expected[name]["uid"]:
                raise RunbookError(f"{name}: deployment UID changed during rollout")
            verify_template_env_absent(live, name)
            pods_verified[name] = verify_pods(
                live, name, captured[name]["clientId"]
            )
    except Exception:
        rollback_results: dict[str, str] = {}
        for name in patched:
            try:
                live = get_json("deployment", name)
                if live.get("metadata", {}).get("uid") != expected[name]["uid"]:
                    rollback_results[name] = "uid-mismatch-not-overwritten"
                    continue
                original = captured[name]["originalEnv"] or []
                operations = [
                    {
                        "op": "replace",
                        "path": "/spec/template/spec/containers/0/env",
                        "value": original,
                    }
                ]
                kubectl(
                    [
                        "-n",
                        NAMESPACE,
                        "patch",
                        "deployment",
                        name,
                        "--type=json",
                        "-p",
                        json.dumps(operations),
                    ]
                )
                kubectl(
                    [
                        "-n",
                        NAMESPACE,
                        "rollout",
                        "status",
                        f"deployment/{name}",
                        f"--timeout={ROLLOUT_TIMEOUT}",
                    ],
                    check=False,
                )
                rollback_results[name] = "restored"
            except Exception:
                rollback_results[name] = "rollback-failed"
        emit(
            "CRITICAL",
            "Workload identity realignment verification failed",
            mode="EXECUTE",
            patchedDeployments=patched,
            rollback=rollback_results,
        )
        raise RunbookError(
            "Verification failed; rollback results: " + json.dumps(rollback_results)
        )

    emit(
        "LOW",
        "Workload identity environment realigned and verified",
        mode="EXECUTE",
        deployments=[
            {
                "name": name,
                "staleEntriesRemoved": captured[name]["removedCount"],
                "patched": name in patched,
                "podsProjectingClientId": pods_verified.get(name, 0),
            }
            for name in TARGET_DEPLOYMENTS
        ],
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit(
            "CRITICAL",
            "Workload identity environment realignment refused",
            error=str(error),
        )
        raise SystemExit(2) from error
