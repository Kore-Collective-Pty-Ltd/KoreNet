#!/usr/bin/env python3
"""Repoint the orphaned korenet-copilot/mcp-postgres ingress backend to mcp-sql.

Fixed-target, single-field change. The only mutation this handler can make is
``spec.rules[0].http.paths[0].backend.service.name`` ``mcp-postgres`` ->
``mcp-sql`` on ingress ``korenet-copilot/mcp-postgres`` (port 8080 unchanged),
sent as a JSON patch whose ``test`` ops bind the ingress uid, the
resourceVersion captured at preflight, the current backend name and the
backend port. Anything outside the exact expected shape fails closed.

Dry-run unless ``execute`` is exactly ``true``. Already-repointed ingress is a
successful no-op. On any post-patch verification failure the captured original
backend is restored with a guarded JSON patch (rollback strategy
``restore-captured-ingress``).
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-MCP-POSTGRES-INGRESS-REPOINT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "REPOINT_MCP_POSTGRES_INGRESS_TO_MCP_SQL"

NAMESPACE = "korenet-copilot"
INGRESS_NAME = "mcp-postgres"
INGRESS_CLASS = "nginx"
HOST = "mcp-postgres.korenet.cloud"
HTTP_PATH = "/"
TLS_SECRET = "wildcardcloudcert-fullchain"
SOURCE_SERVICE = "mcp-postgres"
TARGET_SERVICE = "mcp-sql"
SERVICE_PORT = 8080
REQUIRED_ANNOTATIONS = {
    "nginx.ingress.kubernetes.io/auth-tls-verify-client": "on",
    "nginx.ingress.kubernetes.io/auth-tls-secret": "korenet-copilot/korenet-client-mtls",
}

BACKEND_POINTER = "/spec/rules/0/http/paths/0/backend"
BACKEND_NAME_POINTER = f"{BACKEND_POINTER}/service/name"
BACKEND_PORT_POINTER = f"{BACKEND_POINTER}/service/port/number"

# Fields the API server owns and that legitimately move on any write.
VOLATILE_METADATA = ("resourceVersion", "generation", "managedFields")


class RunbookError(RuntimeError):
    def __init__(
        self, message: str, error_code: str = "RUNBOOK_PRECONDITION_FAILED"
    ) -> None:
        super().__init__(message)
        self.error_code = error_code


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "mcp.postgres.ingress.repoint",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "source": "Scripts/rb_mcp_postgres_ingress_repoint_001.py",
                "component": "runbook-executor",
                "severity": "INFO" if status == "COMPLETED" else "HIGH",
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


def run(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["kubectl", *args], capture_output=True, text=True, timeout=timeout
    )


def require(result: subprocess.CompletedProcess[str], operation: str) -> str:
    if result.returncode != 0:
        raise RunbookError(
            f"{operation} failed: {(result.stderr or result.stdout)[-2000:]}",
            "KUBECTL_FAILED",
        )
    return result.stdout


def parse_json(text: str, what: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
    except json.JSONDecodeError as error:
        raise RunbookError(
            f"Malformed Kubernetes JSON for {what}", "MALFORMED_JSON"
        ) from error
    if not isinstance(value, dict):
        raise RunbookError(f"Unexpected Kubernetes JSON for {what}", "MALFORMED_JSON")
    return value


def get_resource(kind: str, namespace: str, name: str) -> dict[str, Any] | None:
    result = run(
        ["get", kind, name, "-n", namespace, "--ignore-not-found", "-o", "json"]
    )
    require(result, f"read {namespace}/{kind}/{name}")
    if not result.stdout.strip():
        return None
    return parse_json(result.stdout, f"{namespace}/{kind}/{name}")


def list_endpoint_slices(namespace: str, service: str) -> list[dict[str, Any]]:
    result = run(
        [
            "get",
            "endpointslices.discovery.k8s.io",
            "-n",
            namespace,
            "-l",
            f"kubernetes.io/service-name={service}",
            "-o",
            "json",
        ]
    )
    require(result, f"list endpointslices for {namespace}/{service}")
    items = parse_json(result.stdout, f"endpointslices {namespace}/{service}").get(
        "items"
    )
    if not isinstance(items, list):
        raise RunbookError("EndpointSlice list is malformed", "MALFORMED_JSON")
    return items


def backend_of(ingress: dict[str, Any]) -> dict[str, Any]:
    try:
        backend = ingress["spec"]["rules"][0]["http"]["paths"][0]["backend"]
    except (KeyError, IndexError, TypeError) as error:
        raise RunbookError(
            "Ingress has no rules[0].http.paths[0].backend", "INGRESS_SHAPE"
        ) from error
    if not isinstance(backend, dict):
        raise RunbookError("Ingress backend is malformed", "INGRESS_SHAPE")
    return backend


def validate_ingress(ingress: dict[str, Any], expected_uid: str | None) -> str:
    """Fail closed unless the ingress is exactly the fixed target; return backend name."""
    metadata = ingress.get("metadata") or {}
    spec = ingress.get("spec") or {}
    if metadata.get("name") != INGRESS_NAME or metadata.get("namespace") != NAMESPACE:
        raise RunbookError("Ingress identity mismatch", "INGRESS_IDENTITY")
    uid = metadata.get("uid")
    if not isinstance(uid, str) or not uid:
        raise RunbookError("Ingress uid is missing", "INGRESS_IDENTITY")
    if expected_uid is not None and uid != expected_uid:
        raise RunbookError(
            "Ingress uid does not match expectedIngressUid", "INGRESS_IDENTITY"
        )
    if (
        not isinstance(metadata.get("resourceVersion"), str)
        or not metadata["resourceVersion"]
    ):
        raise RunbookError("Ingress resourceVersion is missing", "INGRESS_IDENTITY")
    if metadata.get("deletionTimestamp"):
        raise RunbookError("Ingress is being deleted", "INGRESS_IDENTITY")
    if spec.get("ingressClassName") != INGRESS_CLASS:
        raise RunbookError("Ingress class mismatch", "INGRESS_SHAPE")
    if spec.get("defaultBackend") is not None:
        raise RunbookError(
            "Ingress unexpectedly declares a defaultBackend", "INGRESS_SHAPE"
        )
    rules = spec.get("rules")
    if not isinstance(rules, list) or len(rules) != 1:
        raise RunbookError("Ingress must have exactly one rule", "INGRESS_SHAPE")
    rule = rules[0] or {}
    if rule.get("host") != HOST:
        raise RunbookError("Ingress host mismatch", "INGRESS_SHAPE")
    paths = (rule.get("http") or {}).get("paths")
    if not isinstance(paths, list) or len(paths) != 1:
        raise RunbookError("Ingress rule must have exactly one path", "INGRESS_SHAPE")
    if (paths[0] or {}).get("path") != HTTP_PATH:
        raise RunbookError("Ingress path mismatch", "INGRESS_SHAPE")
    backend = backend_of(ingress)
    if set(backend) != {"service"}:
        raise RunbookError(
            "Ingress backend must be a service backend only", "INGRESS_SHAPE"
        )
    service = backend["service"] or {}
    if set(service) != {"name", "port"} or service.get("port") != {
        "number": SERVICE_PORT
    }:
        raise RunbookError(
            f"Ingress backend port must be exactly {SERVICE_PORT}", "INGRESS_SHAPE"
        )
    name = service.get("name")
    if name not in {SOURCE_SERVICE, TARGET_SERVICE}:
        raise RunbookError(
            f"Unexpected ingress backend service {name!r}", "INGRESS_BACKEND_UNEXPECTED"
        )
    tls = spec.get("tls")
    if tls != [{"hosts": [HOST], "secretName": TLS_SECRET}]:
        raise RunbookError("Ingress TLS block mismatch", "INGRESS_SHAPE")
    annotations = metadata.get("annotations") or {}
    for key, value in REQUIRED_ANNOTATIONS.items():
        if annotations.get(key) != value:
            raise RunbookError(
                f"Required mTLS annotation {key} missing or changed", "INGRESS_MTLS"
            )
    return str(name)


def verify_target_service() -> dict[str, Any]:
    service = get_resource("service", NAMESPACE, TARGET_SERVICE)
    if service is None:
        raise RunbookError(
            f"Target service {NAMESPACE}/{TARGET_SERVICE} is absent",
            "TARGET_SERVICE_ABSENT",
        )
    ports = (service.get("spec") or {}).get("ports") or []
    matching = [
        p for p in ports if isinstance(p, dict) and p.get("port") == SERVICE_PORT
    ]
    if len(matching) != 1:
        raise RunbookError(
            f"Target service must expose exactly one port {SERVICE_PORT}",
            "TARGET_SERVICE_PORT",
        )
    port_name = matching[0].get("name") or ""
    ready_addresses: set[str] = set()
    for item in list_endpoint_slices(NAMESPACE, TARGET_SERVICE):
        slice_ports = item.get("ports") or []
        if not any(
            isinstance(p, dict)
            and (p.get("name") or "") == port_name
            and p.get("port") == SERVICE_PORT
            for p in slice_ports
        ):
            continue
        for endpoint in item.get("endpoints") or []:
            if (endpoint.get("conditions") or {}).get("ready") is True:
                ready_addresses.update(a for a in endpoint.get("addresses") or [] if a)
    if not ready_addresses:
        raise RunbookError(
            f"Target service {TARGET_SERVICE} has no ready endpoint address on port {SERVICE_PORT}",
            "TARGET_SERVICE_NOT_READY",
        )
    return {
        "service": f"{NAMESPACE}/{TARGET_SERVICE}",
        "servicePort": SERVICE_PORT,
        "portName": port_name,
        "readyEndpointAddresses": len(ready_addresses),
    }


def preflight(expected_uid: str | None) -> tuple[dict[str, Any], str, dict[str, Any]]:
    ingress = get_resource("ingress", NAMESPACE, INGRESS_NAME)
    if ingress is None:
        raise RunbookError(
            f"Ingress {NAMESPACE}/{INGRESS_NAME} is absent", "INGRESS_ABSENT"
        )
    current = validate_ingress(ingress, expected_uid)
    target = verify_target_service()
    metadata = ingress["metadata"]
    evidence = {
        "ingress": f"{NAMESPACE}/{INGRESS_NAME}",
        "host": HOST,
        "uid": metadata["uid"],
        "resourceVersion": metadata["resourceVersion"],
        "currentBackend": current,
        "target": target,
    }
    return ingress, current, evidence


def build_patch(uid: str, resource_version: str) -> list[dict[str, Any]]:
    return [
        {"op": "test", "path": "/metadata/uid", "value": uid},
        {"op": "test", "path": "/metadata/resourceVersion", "value": resource_version},
        {"op": "test", "path": BACKEND_NAME_POINTER, "value": SOURCE_SERVICE},
        {"op": "test", "path": BACKEND_PORT_POINTER, "value": SERVICE_PORT},
        {"op": "replace", "path": BACKEND_NAME_POINTER, "value": TARGET_SERVICE},
    ]


def build_rollback_patch(
    uid: str, original_backend: dict[str, Any]
) -> list[dict[str, Any]]:
    return [
        {"op": "test", "path": "/metadata/uid", "value": uid},
        {"op": "test", "path": BACKEND_NAME_POINTER, "value": TARGET_SERVICE},
        {"op": "replace", "path": BACKEND_POINTER, "value": original_backend},
    ]


def normalized(ingress: dict[str, Any]) -> dict[str, Any]:
    """Ingress minus server-owned volatile fields and the one permitted field."""
    clone = copy.deepcopy(ingress)
    clone.pop("status", None)
    metadata = clone.get("metadata") or {}
    for key in VOLATILE_METADATA:
        metadata.pop(key, None)
    try:
        clone["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"][
            "name"
        ] = "<repointed>"
    except (KeyError, IndexError, TypeError) as error:
        raise RunbookError("Ingress backend vanished", "INGRESS_SHAPE") from error
    return clone


def assert_only_backend_changed(before: dict[str, Any], after: dict[str, Any]) -> None:
    if normalized(before) != normalized(after):
        raise RunbookError(
            "Ingress fields other than the backend service name changed",
            "UNEXPECTED_DRIFT",
        )
    if (after.get("metadata") or {}).get("uid") != before["metadata"]["uid"]:
        raise RunbookError("Ingress uid changed", "INGRESS_IDENTITY")
    if backend_of(after).get("service", {}).get("name") != TARGET_SERVICE:
        raise RunbookError(
            "Ingress backend is not mcp-sql after patch", "VERIFY_FAILED"
        )


def patch_ingress(
    patch: list[dict[str, Any]], dry_run: bool
) -> subprocess.CompletedProcess[str]:
    args = [
        "patch",
        "ingress",
        INGRESS_NAME,
        "-n",
        NAMESPACE,
        "--type=json",
        "-p",
        json.dumps(patch, separators=(",", ":")),
        "-o",
        "json",
    ]
    if dry_run:
        args.append("--dry-run=server")
    return run(args)


def execute(original: dict[str, Any], state: dict[str, bool]) -> dict[str, Any]:
    """Patch, read back and verify. `original` is the captured rollback image."""
    metadata = original["metadata"]
    patch = build_patch(metadata["uid"], metadata["resourceVersion"])

    dry = patch_ingress(patch, dry_run=True)
    assert_only_backend_changed(
        original,
        parse_json(require(dry, "ingress JSON patch server dry-run"), "dry-run result"),
    )

    state["patchIssued"] = True
    require(patch_ingress(patch, dry_run=False), "ingress JSON patch")

    after = get_resource("ingress", NAMESPACE, INGRESS_NAME)
    if after is None:
        raise RunbookError("Ingress disappeared after patch", "VERIFY_FAILED")
    assert_only_backend_changed(original, after)
    if validate_ingress(after, metadata["uid"]) != TARGET_SERVICE:
        raise RunbookError("Read-back backend is not mcp-sql", "VERIFY_FAILED")
    target = verify_target_service()
    return {
        "readBackBackend": TARGET_SERVICE,
        "resourceVersionAfter": after["metadata"].get("resourceVersion"),
        "target": target,
    }


def rollback(original: dict[str, Any]) -> bool:
    """Restore the captured backend; True only when read-back proves it."""
    try:
        current = get_resource("ingress", NAMESPACE, INGRESS_NAME)
        if current is None:
            return False
        if backend_of(current) == backend_of(original):
            return True  # the live patch never landed; nothing to restore
        patch = build_rollback_patch(original["metadata"]["uid"], backend_of(original))
        if patch_ingress(patch, dry_run=False).returncode != 0:
            return False
        restored = get_resource("ingress", NAMESPACE, INGRESS_NAME)
    except (RunbookError, subprocess.TimeoutExpired, OSError):
        return False
    return restored is not None and backend_of(restored) == backend_of(original)


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    try:
        if not correlation_id:
            raise RunbookError(
                "KORENET_CORRELATION_ID is required", "CORRELATION_ID_MISSING"
            )
        if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("Runbook ID mismatch", "RUNBOOK_ID_MISMATCH")
        if os.getenv("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
            raise RunbookError("Confirmation phrase mismatch", "CONFIRMATION_MISMATCH")
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
        if not isinstance(parameters, dict):
            raise RunbookError(
                "Runbook parameters must be an object", "PARAMETERS_INVALID"
            )
        intent = parameters.get("executionIntentObject")
        if (
            not isinstance(intent, dict)
            or intent.get("runbookId") != RUNBOOK_ID
            or intent.get("requestedAction") != REQUESTED_ACTION
            or intent.get("movesMoney") is not False
        ):
            raise RunbookError(
                "Matching non-financial executionIntentObject is required",
                "EXECUTION_INTENT_INVALID",
            )
        expected_uid = parameters.get("expectedIngressUid")
        if expected_uid is not None and (
            not isinstance(expected_uid, str) or not expected_uid
        ):
            raise RunbookError(
                "expectedIngressUid must be a non-empty string", "PARAMETERS_INVALID"
            )
        execute_requested = parameters.get("execute")
        if execute_requested not in (None, True, False):
            raise RunbookError("execute must be a boolean", "PARAMETERS_INVALID")

        original, current, evidence = preflight(expected_uid)
        plan: dict[str, Any] = {
            "ingress": f"ingress/{NAMESPACE}/{INGRESS_NAME}",
            "field": "spec.rules[0].http.paths[0].backend.service.name",
            "from": SOURCE_SERVICE,
            "to": TARGET_SERVICE,
            "servicePort": SERVICE_PORT,
            "evidence": evidence,
            "alreadyRepointed": current == TARGET_SERVICE,
        }
        if current == TARGET_SERVICE:
            emit(
                "COMPLETED",
                correlation_id,
                "Ingress already routes to mcp-sql; no change made",
                mode="NO_OP",
                plan=plan,
            )
            return 0
        plan["patch"] = build_patch(evidence["uid"], evidence["resourceVersion"])
        if execute_requested is not True:
            emit(
                "COMPLETED",
                correlation_id,
                "MCP postgres ingress repoint dry-run completed; no API writes",
                mode="DRY_RUN",
                plan=plan,
            )
            return 0

        state = {"patchIssued": False}
        try:
            verification = execute(original, state)
        except Exception as error:  # noqa: BLE001 - every failure must roll back
            rolled_back = rollback(original) if state["patchIssued"] else None
            emit(
                "FAILED",
                correlation_id,
                (
                    "MCP postgres ingress repoint failed; rollback attempted"
                    if state["patchIssued"]
                    else "MCP postgres ingress repoint failed before any live write"
                ),
                errorCode=getattr(error, "error_code", "RUNBOOK_EXECUTION_FAILED"),
                error=str(error),
                patchIssued=state["patchIssued"],
                rollbackSucceeded=rolled_back,
                plan=plan,
            )
            return 10
        emit(
            "COMPLETED",
            correlation_id,
            "MCP postgres ingress repointed to mcp-sql",
            mode="EXECUTE",
            plan=plan,
            verification=verification,
        )
        return 0
    except json.JSONDecodeError as error:
        emit(
            "FAILED",
            correlation_id,
            f"Invalid runbook parameters JSON: {error}",
            errorCode="PARAMETERS_INVALID",
        )
        return 10
    except RunbookError as error:
        emit("FAILED", correlation_id, str(error), errorCode=error.error_code)
        return 10
    except (subprocess.TimeoutExpired, OSError) as error:
        emit(
            "FAILED",
            correlation_id,
            f"kubectl invocation failed: {error}",
            errorCode="KUBECTL_FAILED",
        )
        return 10


if __name__ == "__main__":
    sys.exit(main())
