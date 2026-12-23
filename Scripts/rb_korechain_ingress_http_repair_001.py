#!/usr/bin/env python3
"""RB-KORECHAIN-INGRESS-HTTP-REPAIR-001 — fail-closed ingress backend repair."""

import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import uuid
from typing import Any

RUNBOOK_ID = "RB-KORECHAIN-INGRESS-HTTP-REPAIR-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
CONTEXT = "akskoreneet"
NAMESPACE = "korenet"
INGRESS_NAME = "korenet-akskoreneet-korechain-api"
HOST = "korechain-api.korenet.cloud"
SERVICE_NAME = "korenet-akskoreneet-korechain-api"
HEALTH_URL = "https://korechain-api.korenet.cloud/health"
PROTOCOL_ANNOTATION = "nginx.ingress.kubernetes.io/backend-protocol"
PROTOCOL_POINTER = "/metadata/annotations/nginx.ingress.kubernetes.io~1backend-protocol"
TARGET_PORT = 8080
TARGET_PROTOCOL = "HTTP"
ALLOWED_PARAMETERS = {
    "expectedIngressUid",
    "expectedResourceVersion",
    "expectedSpecSha256",
    "executionIntentObject",
    "execute",
}
REQUIRED_INTENT_KEYS = {"runbookId", "requestedAction", "movesMoney"}
HEX64 = re.compile(r"^[0-9a-f]{64}$")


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


def validate_parameters(parameters: dict[str, Any]) -> tuple[str, str, str]:
    uid = parameters.get("expectedIngressUid")
    if not isinstance(uid, str) or not uid:
        raise RunbookError("expectedIngressUid must be a non-empty string")
    resource_version = parameters.get("expectedResourceVersion")
    if not isinstance(resource_version, str) or not resource_version.isdigit():
        raise RunbookError("expectedResourceVersion must be a numeric string")
    spec_hash = parameters.get("expectedSpecSha256")
    if not isinstance(spec_hash, str) or not HEX64.fullmatch(spec_hash):
        raise RunbookError("expectedSpecSha256 must be a lowercase sha256 hex digest")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or not REQUIRED_INTENT_KEYS.issubset(intent):
        raise RunbookError(
            "executionIntentObject must contain runbookId, requestedAction and movesMoney"
        )
    if intent.get("runbookId") != RUNBOOK_ID:
        raise RunbookError(
            "executionIntentObject runbookId does not match this handler"
        )
    if intent.get("requestedAction") != "REPAIR_KORECHAIN_INGRESS_HTTP_BACKEND":
        raise RunbookError(
            "executionIntentObject requestedAction does not match this repair"
        )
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
    return uid, resource_version, spec_hash


def kubectl(
    arguments: list[str], input_text: str | None = None, check: bool = True
) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        ["kubectl", "--context", CONTEXT, *arguments],
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
        timeout=120,
    )
    if check and completed.returncode != 0:
        raise RunbookError(
            f"kubectl {' '.join(arguments[:3])} failed: {completed.stderr.strip()[:300]}"
        )
    return completed


def read_ingress() -> dict[str, Any]:
    completed = kubectl(["-n", NAMESPACE, "get", "ingress", INGRESS_NAME, "-o", "json"])
    try:
        ingress = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError("kubectl returned malformed ingress JSON") from error
    if not isinstance(ingress, dict):
        raise RunbookError("kubectl returned a non-object ingress")
    return ingress


def locate_root_path(ingress: dict[str, Any]) -> tuple[int, int, dict[str, Any]]:
    rules = ingress.get("spec", {}).get("rules")
    if not isinstance(rules, list):
        raise RunbookError("Ingress spec.rules is missing")
    host_indexes = [
        index for index, rule in enumerate(rules) if rule.get("host") == HOST
    ]
    if len(host_indexes) != 1:
        raise RunbookError(f"Expected exactly one rule for host {HOST}")
    rule_index = host_indexes[0]
    paths = rules[rule_index].get("http", {}).get("paths")
    if not isinstance(paths, list) or not paths:
        raise RunbookError(f"Host {HOST} has no HTTP paths")
    root_indexes = [
        index for index, path in enumerate(paths) if path.get("path") == "/"
    ]
    if len(root_indexes) != 1:
        raise RunbookError(f"Expected exactly one root path for host {HOST}")
    path_index = root_indexes[0]
    backend = paths[path_index].get("backend", {}).get("service", {})
    if backend.get("name") != SERVICE_NAME:
        raise RunbookError(f"Root path backend service is not {SERVICE_NAME}")
    return rule_index, path_index, backend


def current_state(ingress: dict[str, Any]) -> tuple[int, int, int | None, str | None]:
    rule_index, path_index, backend = locate_root_path(ingress)
    port = backend.get("port", {}).get("number")
    if not isinstance(port, int):
        raise RunbookError("Root path backend service port number is missing")
    annotations = ingress.get("metadata", {}).get("annotations") or {}
    protocol = annotations.get(PROTOCOL_ANNOTATION)
    return rule_index, path_index, port, protocol


def verify_preconditions(
    ingress: dict[str, Any], uid: str, resource_version: str, spec_hash: str
) -> None:
    metadata = ingress.get("metadata", {})
    if metadata.get("uid") != uid:
        raise RunbookError("Ingress UID does not match expectedIngressUid")
    if str(metadata.get("resourceVersion")) != resource_version:
        raise RunbookError(
            "Ingress resourceVersion does not match expectedResourceVersion"
        )
    actual_hash = canonical_sha256(ingress.get("spec"))
    if actual_hash != spec_hash:
        raise RunbookError("Ingress spec sha256 does not match expectedSpecSha256")


def build_patch(
    rule_index: int,
    path_index: int,
    uid: str,
    resource_version: str,
    port: int,
    protocol: str,
    annotation_present: bool,
) -> list[dict[str, Any]]:
    port_pointer = (
        f"/spec/rules/{rule_index}/http/paths/{path_index}"
        "/backend/service/port/number"
    )
    return [
        {"op": "test", "path": "/metadata/uid", "value": uid},
        {"op": "test", "path": "/metadata/resourceVersion", "value": resource_version},
        {"op": "replace", "path": port_pointer, "value": port},
        {
            "op": "replace" if annotation_present else "add",
            "path": PROTOCOL_POINTER,
            "value": protocol,
        },
    ]


def check_health() -> None:
    request = urllib.request.Request(HEALTH_URL, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status = response.status
    except urllib.error.HTTPError as error:
        raise RunbookError(
            f"External health endpoint returned HTTP {error.code}"
        ) from error
    except urllib.error.URLError as error:
        raise RunbookError("External health endpoint is unreachable") from error
    if status != 200:
        raise RunbookError(f"External health endpoint returned HTTP {status}")


def rollback(
    rule_index: int,
    path_index: int,
    uid: str,
    original_port: int,
    original_protocol: str | None,
    patched_port: int,
    patched_protocol: str,
) -> bool:
    try:
        current = read_ingress()
        metadata = current.get("metadata", {})
        if metadata.get("uid") != uid:
            return False
        _, _, live_port, live_protocol = current_state(current)
        if (live_port, live_protocol) not in {
            (patched_port, patched_protocol),
            (original_port, original_protocol),
        }:
            return False
        if (live_port, live_protocol) == (original_port, original_protocol):
            return True
        operations = build_patch(
            rule_index,
            path_index,
            uid,
            str(metadata.get("resourceVersion")),
            original_port,
            original_protocol if original_protocol is not None else "GRPC",
            original_protocol is not None,
        )
        kubectl(
            [
                "-n",
                NAMESPACE,
                "patch",
                "ingress",
                INGRESS_NAME,
                "--type=json",
                "-p",
                json.dumps(operations),
            ]
        )
        return True
    except Exception:
        return False


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")

    parameters = load_parameters()
    uid, resource_version, spec_hash = validate_parameters(parameters)
    ingress = read_ingress()
    verify_preconditions(ingress, uid, resource_version, spec_hash)
    rule_index, path_index, original_port, original_protocol = current_state(ingress)
    already_correct = (original_port, original_protocol) == (
        TARGET_PORT,
        TARGET_PROTOCOL,
    )

    if parameters.get("execute") is not True:
        emit(
            "LOW",
            "Korechain ingress HTTP repair dry-run completed",
            mode="DRY_RUN",
            ingressName=INGRESS_NAME,
            namespace=NAMESPACE,
            context=CONTEXT,
            host=HOST,
            backendService=SERVICE_NAME,
            currentBackendPort=original_port,
            currentBackendProtocol=original_protocol,
            targetBackendPort=TARGET_PORT,
            targetBackendProtocol=TARGET_PROTOCOL,
            changeRequired=not already_correct,
        )
        return 0

    patched = False
    if not already_correct:
        operations = build_patch(
            rule_index,
            path_index,
            uid,
            resource_version,
            TARGET_PORT,
            TARGET_PROTOCOL,
            original_protocol is not None,
        )
        kubectl(
            [
                "-n",
                NAMESPACE,
                "patch",
                "ingress",
                INGRESS_NAME,
                "--type=json",
                "-p",
                json.dumps(operations),
            ]
        )
        patched = True

    try:
        verified = read_ingress()
        _, _, live_port, live_protocol = current_state(verified)
        if (live_port, live_protocol) != (TARGET_PORT, TARGET_PROTOCOL):
            raise RunbookError(
                "Ingress backend port/protocol verification failed after patch"
            )
        check_health()
    except Exception:
        rolled_back = False
        if patched:
            rolled_back = rollback(
                rule_index,
                path_index,
                uid,
                original_port,
                original_protocol,
                TARGET_PORT,
                TARGET_PROTOCOL,
            )
        emit(
            "CRITICAL",
            "Korechain ingress HTTP repair verification failed",
            mode="EXECUTE",
            rollbackRestored=rolled_back,
        )
        raise RunbookError(
            "Verification failed; rollback "
            + ("restored prior state" if rolled_back else "could not be confirmed")
        )

    emit(
        "LOW",
        "Korechain ingress backend repaired to HTTP/8080 and verified",
        mode="EXECUTE",
        ingressName=INGRESS_NAME,
        host=HOST,
        backendService=SERVICE_NAME,
        backendPort=TARGET_PORT,
        backendProtocol=TARGET_PROTOCOL,
        patchApplied=patched,
        healthEndpointStatus=200,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "Korechain ingress HTTP repair refused", error=str(error))
        raise SystemExit(2) from error
