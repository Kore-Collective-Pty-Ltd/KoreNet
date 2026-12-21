"""Fixed-target Chat web/API image rollout through the approved executor only."""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import uuid
from datetime import datetime, timezone

from rb_gadget_portal_rollout_001 import (
    RunbookError,
    Scripts,
    command,
    fingerprint,
    http_bytes,
    http_json,
    ready,
    unmanaged,
)

RUNBOOK_ID = "RB-CHAT-GATEWAY-ROLLOUT-001"
ACTION = "ROLLOUT_CHAT_GATEWAY_IMAGE"
NAMESPACE = "korenet-copilot"
DEPLOYMENT = CONTAINER = "chat-gateway"
ORIGIN = "https://chat.korenet.cloud"
APPROVED_IMAGE = (
    "korenetsacr.azurecr.io/chat-gateway@sha256:"
    "35f172d5ba5807b3eb6423cef08beab7577348602d59bb5dc9f290f68c09ea1a"
)
IMAGE_PATTERN = re.compile(
    r"korenetsacr\.azurecr\.io/chat-gateway(?::[A-Za-z0-9_.-]+)?@sha256:[a-f0-9]{64}"
)


def deployment() -> dict:
    value = json.loads(
        command("get", "deployment", DEPLOYMENT, "-n", NAMESPACE, "-o", "json")
    )
    if not isinstance(value, dict) or not isinstance(value.get("spec"), dict):
        raise RunbookError("Invalid Chat deployment response")
    metadata = value.get("metadata", {})
    if not all(metadata.get(key) for key in ("uid", "resourceVersion", "generation")):
        raise RunbookError("Chat deployment identity is incomplete")
    return value


def container_index(value: dict) -> int:
    matches = [
        index
        for index, item in enumerate(value["spec"]["template"]["spec"]["containers"])
        if item.get("name") == CONTAINER
    ]
    if len(matches) != 1:
        raise RunbookError("Expected exactly one Chat gateway container")
    return matches[0]


def image(value: dict) -> str:
    return value["spec"]["template"]["spec"]["containers"][container_index(value)][
        "image"
    ]


def validate(parameters: dict) -> None:
    required = {
        "image",
        "expectedCurrentImage",
        "expectedDeploymentUid",
        "expectedDeploymentSpecSha256",
        "executionIntentObject",
    }
    if not isinstance(parameters, dict) or not required <= parameters.keys():
        raise RunbookError("Required Chat rollout parameters are missing")
    if parameters.keys() - (required | {"execute"}):
        raise RunbookError("Unsupported Chat rollout parameters")
    if parameters["image"] != APPROVED_IMAGE:
        raise RunbookError("Only the tested immutable Chat candidate is approved")
    if not isinstance(
        parameters["expectedCurrentImage"], str
    ) or not IMAGE_PATTERN.fullmatch(parameters["expectedCurrentImage"]):
        raise RunbookError("An exact immutable Chat rollback image is required")
    if not isinstance(parameters["expectedDeploymentUid"], str):
        raise RunbookError("Deployment UID must be a UUID")
    uuid.UUID(parameters["expectedDeploymentUid"])
    if not isinstance(
        parameters["expectedDeploymentSpecSha256"], str
    ) or not re.fullmatch(r"[a-f0-9]{64}", parameters["expectedDeploymentSpecSha256"]):
        raise RunbookError("Deployment spec SHA-256 is required")
    if type(parameters.get("execute", False)) is not bool:
        raise RunbookError("execute must be a boolean")
    intent = parameters["executionIntentObject"]
    if (
        not isinstance(intent, dict)
        or intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != ACTION
    ):
        raise RunbookError("Chat execution intent identity mismatch")
    if (
        intent.get("movesMoney") is not False
        or intent.get("setsCustomerVisible") is not True
    ):
        raise RunbookError("Chat execution intent effects mismatch")


def patch(before: dict, after: dict) -> None:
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
        "deployment",
        DEPLOYMENT,
        "-n",
        NAMESPACE,
        "--type=json",
        "-p",
        json.dumps(payload, separators=(",", ":")),
    )


def verify_deployment(expected: dict) -> None:
    command(
        "rollout",
        "status",
        f"deployment/{DEPLOYMENT}",
        "-n",
        NAMESPACE,
        "--timeout=300s",
    )
    current = deployment()
    if (
        current["metadata"]["uid"] != expected["metadata"]["uid"]
        or current["spec"] != expected["spec"]
    ):
        raise RunbookError("Chat deployment identity or full spec changed")
    ready(current)


def verify_public() -> None:
    if http_json(ORIGIN + "/health").get("service") != "chat-gateway":
        raise RunbookError("Public health is not the Chat gateway")
    auth = http_json(ORIGIN + "/api/auth/config")
    if auth.get("enabled") is not True or not all(
        auth.get(key) for key in ("tenantId", "clientId", "audience", "scopes")
    ):
        raise RunbookError("Chat delegated authentication is not configured")
    page = http_bytes(ORIGIN + "/").decode("utf-8")
    if "KoreNet Chat" not in page or "Swagger UI" in page:
        raise RunbookError("Public Chat web application is missing")
    parser = Scripts()
    parser.feed(page)
    if len(parser.assets) != 1:
        raise RunbookError("Expected one Chat application module")
    bundle = http_bytes(ORIGIN + parser.assets[0])
    for marker in (b"Global Audit", b"/api/audit/workspace", b"OmegaFinal"):
        if marker not in bundle:
            raise RunbookError("Chat candidate audit UI bundle is missing")
    for path in ("/api/audit/workspace", "/api/audit/missions/OMP-W001"):
        try:
            http_bytes(ORIGIN + path)
        except RunbookError as error:
            import urllib.error

            if not isinstance(
                error.__cause__, urllib.error.HTTPError
            ) or error.__cause__.code not in (401, 403):
                raise
        else:
            raise RunbookError("Anonymous Chat audit evidence access was allowed")


def verify_delivery(correlation_id: str) -> None:
    base = "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000"
    event = {
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "eventType": "chat.rollout.preflight",
        "source": RUNBOOK_ID,
        "severity": "LOW",
        "topic": "korenet-infrastructure-errors",
        "component": RUNBOOK_ID,
        "errorCode": "CHAT_ROLLOUT_PREFLIGHT",
        "message": "Chat image rollout preflight; no financial state change.",
    }
    failures = []
    for kind, path, payload in (
        ("EventBus", "/api/v1/events/error", event),
        (
            "Teams",
            "/api/v1/teams/send-message",
            {
                "channel_name": "KoreNet Compliance & Operations",
                "message": json.dumps(event),
            },
        ),
    ):
        try:
            receipt = http_json(base + path, payload)
            if kind == "EventBus":
                confirmed = bool(receipt.get("messageId")) and "service-bus" in str(
                    receipt.get("publisher", "")
                )
            else:
                confirmed = (
                    receipt.get("status") == "SENT"
                    and isinstance(receipt.get("message"), dict)
                    and receipt["message"].get("delivered") is True
                )
            if not confirmed:
                raise RunbookError("Delivery receipt not confirmed")
        except (RunbookError, ValueError, OSError) as error:
            failures.append(f"{kind}: {error}")
    if failures:
        raise RunbookError(
            "Chat audit delivery preflight failed: " + "; ".join(failures)
        )


def rollout(parameters: dict, correlation_id: str) -> dict:
    validate(parameters)
    original = deployment()
    unmanaged(original)
    ready(original)
    if original["metadata"]["uid"] != parameters["expectedDeploymentUid"]:
        raise RunbookError("Chat deployment UID changed")
    if (
        image(original) != parameters["expectedCurrentImage"]
        or fingerprint(original["spec"]) != parameters["expectedDeploymentSpecSha256"]
    ):
        raise RunbookError("Chat approved deployment baseline changed")
    if not parameters.get("execute", False):
        return {"status": "DRY_RUN_VALIDATED", "executed": False}
    verify_delivery(correlation_id)
    if image(original) == parameters["image"]:
        verify_public()
        return {"status": "ALREADY_APPLIED", "executed": False}
    proposed = copy.deepcopy(original)
    proposed["spec"]["template"]["spec"]["containers"][container_index(original)][
        "image"
    ] = parameters["image"]
    try:
        patch(original, proposed)
        verify_deployment(proposed)
        verify_public()
    except (RunbookError, ValueError, OSError, subprocess.SubprocessError) as failure:
        try:
            current = deployment()
            if current["metadata"]["uid"] != original["metadata"]["uid"] or current[
                "spec"
            ] not in (original["spec"], proposed["spec"]):
                raise RunbookError(
                    "Refusing rollback over replacement or concurrent Chat changes"
                )
            if current["spec"] != original["spec"]:
                patch(current, original)
            verify_deployment(original)
        except (
            RunbookError,
            ValueError,
            OSError,
            subprocess.SubprocessError,
        ) as recovery:
            raise RunbookError(
                "Chat rollout failed; rollback requires review"
            ) from recovery
        raise RunbookError(
            "Chat rollout failed; original full deployment spec restored"
        ) from failure
    return {"status": "ROLLED_OUT", "executed": True, "image": parameters["image"]}


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        uuid.UUID(correlation_id)
        if (
            os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID
            or os.environ.get("KORENET_CONFIRMATION_PHRASE")
            != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
        ):
            raise RunbookError(
                "Approved executor identity and exact confirmation are required"
            )
        result = rollout(
            json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")),
            correlation_id,
        )
    except (RunbookError, ValueError, OSError, subprocess.SubprocessError) as error:
        result = {"status": "FAILED", "reason": str(error)}
    print(
        json.dumps(
            {
                **result,
                "eventType": "chat.gateway.rollout",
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
