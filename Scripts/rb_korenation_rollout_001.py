"""Fixed-target KoreNation image + gRPC port rollout. Invoke only via the approved executor.

Moves the default/korenation deployment from the live HTTP-only image to the
Redis-backed registry image, declares containerPort 50051, maps
ConnectionStrings__Redis from korenet-secrets (secretKeyRef, value never read),
then repoints the Service grpc port 50051 -> 50051. Every mutation is a
compare-and-swap on UID, resourceVersion and full spec; any failed gate restores
the original deployment spec and Service ports. No financial state is touched.
"""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import uuid
from datetime import datetime, timezone
from typing import Any

from rb_gadget_portal_rollout_001 import (
    RunbookError,
    command,
    fingerprint,
    http_json,
    ready,
    unmanaged,
)

RUNBOOK_ID = "RB-KORENATION-ROLLOUT-001"
ACTION = "ROLLOUT_KORENATION_REDIS_GRPC"
NAMESPACE = "default"
DEPLOYMENT = CONTAINER = SERVICE = "korenation"
LIVE_IMAGE = (
    "korenetsacr.azurecr.io/korenet/korenation-module@sha256:"
    "31aa5d51b25f12cfe7eca5b493a7f994e445726588c6bc324f7c5424cf3db831"
)
TARGET_IMAGE = (
    "korenetsacr.azurecr.io/korenet/korenation-module@sha256:"
    "32ea9e4d3ab8e76eb8fc9a9a593b96fb7728605ee1c12dad763277304a0cebef"
)
HTTP_PORT = 8080
GRPC_PORT = 50051
REDIS_ENV = "ConnectionStrings__Redis"
REDIS_ENV_ALIASES = (REDIS_ENV, "REDIS_CONNECTION_STRING")
REDIS_SECRET = {"name": "korenet-secrets", "key": REDIS_ENV, "optional": False}
READY_URL = f"http://{SERVICE}.{NAMESPACE}.svc.cluster.local/health/ready"
GRPC_TARGET = f"{SERVICE}.{NAMESPACE}.svc.cluster.local:{GRPC_PORT}"
GRPC_SERVICE = "/korenation.KoreNationService/"
PASSPORT_NOT_FOUND = "Passport not found"
HASH_PATTERN = re.compile(r"[a-f0-9]{64}")
REQUIRED = {
    "image",
    "expectedCurrentImage",
    "expectedDeploymentUid",
    "expectedDeploymentSpecSha256",
    "expectedServiceUid",
    "expectedServiceSpecSha256",
    "executionIntentObject",
}
RECOVERABLE = (RunbookError, ValueError, OSError, subprocess.SubprocessError)


# ---------- Kubernetes reads ----------


def resource(kind: str, name: str) -> dict[str, Any]:
    document = json.loads(command("get", kind, name, "-n", NAMESPACE, "-o", "json"))
    if (
        not isinstance(document, dict)
        or not isinstance(document.get("metadata"), dict)
        or not isinstance(document.get("spec"), dict)
        or not all(document["metadata"].get(key) for key in ("uid", "resourceVersion"))
    ):
        raise RunbookError(f"Invalid Kubernetes resource: {kind}/{name}")
    return document


def deployment() -> dict[str, Any]:
    value = resource("deployment", DEPLOYMENT)
    if not value["metadata"].get("generation"):
        raise RunbookError("KoreNation deployment identity is incomplete")
    return value


def service() -> dict[str, Any]:
    return resource("service", SERVICE)


def container_index(value: dict[str, Any]) -> int:
    matches = [
        index
        for index, item in enumerate(value["spec"]["template"]["spec"]["containers"])
        if item.get("name") == CONTAINER
    ]
    if len(matches) != 1:
        raise RunbookError("Expected exactly one korenation container")
    return matches[0]


def container(value: dict[str, Any]) -> dict[str, Any]:
    return value["spec"]["template"]["spec"]["containers"][container_index(value)]


def image(value: dict[str, Any]) -> str:
    return container(value)["image"]


# ---------- Parameter validation ----------


def validate(parameters: dict[str, Any]) -> None:
    if not isinstance(parameters, dict) or not REQUIRED <= parameters.keys():
        raise RunbookError("Required KoreNation rollout parameters are missing")
    if parameters.keys() - (REQUIRED | {"execute"}):
        raise RunbookError("Unsupported KoreNation rollout parameters")
    if parameters["image"] != TARGET_IMAGE:
        raise RunbookError("Only the reviewed Redis-backed KoreNation digest is approved")
    if parameters["expectedCurrentImage"] != LIVE_IMAGE:
        raise RunbookError("The attested live KoreNation rollback digest is required")
    for key in ("expectedDeploymentUid", "expectedServiceUid"):
        if not isinstance(parameters[key], str):
            raise RunbookError(f"{key} must be a UUID")
        uuid.UUID(parameters[key])
    for key in ("expectedDeploymentSpecSha256", "expectedServiceSpecSha256"):
        if not isinstance(parameters[key], str) or not HASH_PATTERN.fullmatch(parameters[key]):
            raise RunbookError(f"{key} must be a SHA-256 digest")
    if type(parameters.get("execute", False)) is not bool:
        raise RunbookError("execute must be a boolean")
    intent = parameters["executionIntentObject"]
    if (
        not isinstance(intent, dict)
        or intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != ACTION
    ):
        raise RunbookError("KoreNation execution intent identity mismatch")
    if intent.get("movesMoney") is not False or intent.get("setsCustomerVisible") is not False:
        raise RunbookError("KoreNation execution intent effects mismatch")


# ---------- Target state ----------


def target_deployment(original: dict[str, Any]) -> dict[str, Any]:
    proposed = copy.deepcopy(original)
    item = container(proposed)
    item["image"] = TARGET_IMAGE

    ports = item.setdefault("ports", [])
    if not any(p.get("containerPort") == HTTP_PORT for p in ports):
        raise RunbookError("Live korenation container no longer declares port 8080")
    grpc_ports = [p for p in ports if p.get("name") == "grpc" or p.get("containerPort") == GRPC_PORT]
    if not grpc_ports:
        ports.append({"name": "grpc", "containerPort": GRPC_PORT, "protocol": "TCP"})
    elif any(p.get("containerPort") != GRPC_PORT for p in grpc_ports):
        raise RunbookError("Existing grpc container port conflicts with 50051")

    env = item.setdefault("env", [])
    existing = [e for e in env if e.get("name") in REDIS_ENV_ALIASES]
    wanted = {"name": REDIS_ENV, "valueFrom": {"secretKeyRef": dict(REDIS_SECRET)}}
    if not existing:
        env.append(wanted)
    elif existing != [wanted]:
        raise RunbookError("Unexpected Redis environment source on korenation; review required")
    return proposed


def target_service(original: dict[str, Any], deployment_value: dict[str, Any]) -> dict[str, Any]:
    spec = original["spec"]
    if spec.get("type") == "ExternalName":
        raise RunbookError("KoreNation Service must not be ExternalName")
    selector = spec.get("selector") or {}
    labels = deployment_value["spec"]["template"]["metadata"].get("labels", {})
    if not selector or any(labels.get(k) != v for k, v in selector.items()):
        raise RunbookError("KoreNation Service selector does not select the deployment")
    ports = spec.get("ports", [])
    http = [p for p in ports if p.get("port") == 80]
    grpc = [p for p in ports if p.get("port") == GRPC_PORT]
    if len(ports) != 2 or len(http) != 1 or len(grpc) != 1:
        raise RunbookError("Unexpected KoreNation Service port layout")
    if http[0].get("targetPort") not in (HTTP_PORT, "http"):
        raise RunbookError("KoreNation Service http port no longer targets 8080")
    if grpc[0].get("targetPort") not in (HTTP_PORT, GRPC_PORT, "grpc"):
        raise RunbookError("KoreNation Service grpc port has an unexpected target")
    proposed = copy.deepcopy(original)
    for port in proposed["spec"]["ports"]:
        if port.get("port") == GRPC_PORT:
            port["targetPort"] = GRPC_PORT
    return proposed


# ---------- Mutations ----------


def patch(kind: str, name: str, before: dict[str, Any], after: dict[str, Any]) -> None:
    payload = [
        {"op": "test", "path": "/metadata/uid", "value": before["metadata"]["uid"]},
        {
            "op": "test",
            "path": "/metadata/resourceVersion",
            "value": before["metadata"]["resourceVersion"],
        },
        {"op": "test", "path": "/spec", "value": before["spec"]},
        {"op": "replace", "path": "/spec", "value": after["spec"]},
    ]
    command(
        "patch",
        kind,
        name,
        "-n",
        NAMESPACE,
        "--type=json",
        "-p",
        json.dumps(payload, separators=(",", ":")),
    )


def verify_deployment(expected: dict[str, Any]) -> None:
    command("rollout", "status", f"deployment/{DEPLOYMENT}", "-n", NAMESPACE, "--timeout=300s")
    current = deployment()
    if current["metadata"]["uid"] != expected["metadata"]["uid"] or current["spec"] != expected["spec"]:
        raise RunbookError("KoreNation deployment identity or full spec changed")
    ready(current)


def verify_service(expected: dict[str, Any]) -> None:
    current = service()
    if current["metadata"]["uid"] != expected["metadata"]["uid"] or current["spec"] != expected["spec"]:
        raise RunbookError("KoreNation Service identity or spec changed")


# ---------- Health gates ----------


def verify_http_ready() -> None:
    body = http_json(READY_URL)
    if body.get("status") != "ready" or body.get("module") != "KoreNation":
        raise RunbookError("KoreNation /health/ready did not report ready")


def _varint(data: bytes, offset: int) -> tuple[int, int]:
    result = shift = 0
    while True:
        if offset >= len(data):
            raise RunbookError("Truncated protobuf varint")
        byte = data[offset]
        offset += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result, offset
        shift += 7
        if shift > 63:
            raise RunbookError("Invalid protobuf varint")


def decode_fields(data: bytes) -> dict[int, list[int | bytes]]:
    fields: dict[int, list[int | bytes]] = {}
    offset = 0
    while offset < len(data):
        key, offset = _varint(data, offset)
        number, wire = key >> 3, key & 7
        if wire == 0:
            value, offset = _varint(data, offset)
        elif wire == 2:
            length, offset = _varint(data, offset)
            if offset + length > len(data):
                raise RunbookError("Truncated protobuf field")
            value, offset = data[offset : offset + length], offset + length
        else:
            raise RunbookError(f"Unsupported protobuf wire type {wire}")
        fields.setdefault(number, []).append(value)
    return fields


def encode_string(number: int, value: str) -> bytes:
    raw = value.encode()
    length = len(raw)
    prefix = bytearray()
    while True:
        byte = length & 0x7F
        length >>= 7
        prefix.append(byte | (0x80 if length else 0))
        if not length:
            break
    return bytes([(number << 3) | 2]) + bytes(prefix) + raw


def grpc_unary(method: str, payload: bytes, correlation_id: str) -> bytes:
    try:
        import grpc  # type: ignore[import-not-found]
    except ImportError as error:
        raise RunbookError("grpcio is required for the KoreNation gRPC health gate") from error
    with grpc.insecure_channel(GRPC_TARGET) as channel:
        call = channel.unary_unary(GRPC_SERVICE + method)
        try:
            return call(payload, timeout=15, metadata=(("x-correlation-id", correlation_id),))
        except grpc.RpcError as error:
            raise RunbookError(f"gRPC {method} failed ({error.code().name})") from error


def require_grpc_client() -> None:
    try:
        import grpc  # type: ignore[import-not-found]  # noqa: F401
    except ImportError as error:
        raise RunbookError("grpcio is required for the KoreNation gRPC health gate") from error


def verify_grpc(correlation_id: str) -> None:
    health = decode_fields(grpc_unary("GetHealth", b"", correlation_id))
    if health.get(1) != [1]:
        raise RunbookError("KoreNation gRPC GetHealth did not report healthy")
    # A read-only registry lookup proves the Redis-backed RegistryStore answers.
    probe = encode_string(1, f"RB-KORENATION-PROBE-{correlation_id}")
    validation = decode_fields(grpc_unary("ValidateGlobalPassport", probe, correlation_id))
    if validation.get(1) or validation.get(8) != [PASSPORT_NOT_FOUND.encode()]:
        raise RunbookError("KoreNation registry read probe returned an unexpected result")


def verify_delivery(correlation_id: str) -> None:
    base = "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000"
    event = {
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "eventType": "korenation.rollout.preflight",
        "source": RUNBOOK_ID,
        "severity": "LOW",
        "topic": "korenet-infrastructure-errors",
        "component": RUNBOOK_ID,
        "errorCode": "KORENATION_ROLLOUT_PREFLIGHT",
        "message": "KoreNation image/gRPC port rollout preflight; no financial state change.",
    }
    failures = []
    for kind, path, payload in (
        ("EventBus", "/api/v1/events/error", event),
        (
            "Teams",
            "/api/v1/teams/send-message",
            {"channel_name": "KoreNet Compliance & Operations", "message": json.dumps(event)},
        ),
    ):
        try:
            receipt = http_json(base + path, payload)
            if kind == "EventBus":
                confirmed = bool(receipt.get("messageId")) and "service-bus" in str(receipt.get("publisher", ""))
            else:
                confirmed = (
                    receipt.get("status") == "SENT"
                    and isinstance(receipt.get("message"), dict)
                    and receipt["message"].get("delivered") is True
                )
            if not confirmed:
                raise RunbookError("Delivery receipt not confirmed")
        except RECOVERABLE as error:
            failures.append(f"{kind}: {error}")
    if failures:
        raise RunbookError("KoreNation delivery preflight failed: " + "; ".join(failures))


# ---------- Orchestration ----------


def _restore(kind: str, read, original: dict[str, Any], proposed: dict[str, Any]) -> None:
    current = read()
    if current["metadata"]["uid"] != original["metadata"]["uid"] or current["spec"] not in (
        original["spec"],
        proposed["spec"],
    ):
        raise RunbookError(f"Refusing {kind} rollback over replacement or concurrent changes")
    if current["spec"] != original["spec"]:
        patch(kind, current["metadata"].get("name", SERVICE), current, original)


def rollout(parameters: dict[str, Any], correlation_id: str) -> dict[str, Any]:
    validate(parameters)
    original_deployment = deployment()
    original_service = service()
    unmanaged(original_deployment)
    unmanaged(original_service)
    ready(original_deployment)
    if original_deployment["metadata"]["uid"] != parameters["expectedDeploymentUid"]:
        raise RunbookError("KoreNation deployment UID changed")
    if original_service["metadata"]["uid"] != parameters["expectedServiceUid"]:
        raise RunbookError("KoreNation Service UID changed")
    if fingerprint(original_deployment["spec"]) != parameters["expectedDeploymentSpecSha256"]:
        raise RunbookError("KoreNation deployment spec changed since approval")
    if fingerprint(original_service["spec"]) != parameters["expectedServiceSpecSha256"]:
        raise RunbookError("KoreNation Service spec changed since approval")

    current_image = image(original_deployment)
    if current_image not in (LIVE_IMAGE, TARGET_IMAGE):
        raise RunbookError("KoreNation is running an unapproved image")
    proposed_deployment = target_deployment(original_deployment)
    proposed_service = target_service(original_service, proposed_deployment)
    plan = {
        "deploymentChanged": proposed_deployment["spec"] != original_deployment["spec"],
        "serviceChanged": proposed_service["spec"] != original_service["spec"],
        "rollbackImage": LIVE_IMAGE,
        "targetImage": TARGET_IMAGE,
    }
    if not parameters.get("execute", False):
        return {"status": "DRY_RUN_VALIDATED", "executed": False, **plan}

    require_grpc_client()
    verify_delivery(correlation_id)
    if not plan["deploymentChanged"] and not plan["serviceChanged"]:
        verify_http_ready()
        verify_grpc(correlation_id)
        return {"status": "ALREADY_APPLIED", "executed": False, **plan}

    try:
        if plan["deploymentChanged"]:
            patch("deployment", DEPLOYMENT, original_deployment, proposed_deployment)
        verify_deployment(proposed_deployment)
        verify_http_ready()
        if plan["serviceChanged"]:
            patch("service", SERVICE, original_service, proposed_service)
        verify_service(proposed_service)
        verify_grpc(correlation_id)
    except RECOVERABLE as failure:
        try:
            _restore("service", service, original_service, proposed_service)
            _restore("deployment", deployment, original_deployment, proposed_deployment)
            verify_service(original_service)
            verify_deployment(original_deployment)
        except RECOVERABLE as recovery:
            raise RunbookError("KoreNation rollout failed; rollback requires review") from recovery
        raise RunbookError(
            "KoreNation rollout failed; original deployment spec and Service ports restored"
        ) from failure
    return {"status": "ROLLED_OUT", "executed": True, **plan}


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        uuid.UUID(correlation_id)
        if (
            os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID
            or os.environ.get("KORENET_CONFIRMATION_PHRASE") != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
        ):
            raise RunbookError("Approved executor identity and exact confirmation are required")
        result = rollout(json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")), correlation_id)
    except RECOVERABLE as error:
        result = {"status": "FAILED", "reason": str(error)}
    print(
        json.dumps(
            {
                **result,
                "eventType": "korenation.rollout",
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": RUNBOOK_ID,
                "topic": "korenet-infrastructure-errors",
                "severity": "HIGH" if result["status"] == "FAILED" else "LOW",
            }
        ),
        flush=True,
    )
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
