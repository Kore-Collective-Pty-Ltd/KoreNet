#!/usr/bin/env python3
"""Expand the fixed KoreNet infrastructure audit topic without deleting messages."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-AUDIT-TOPIC-CAPACITY-REPAIR-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "EXPAND_INFRASTRUCTURE_AUDIT_TOPIC_CAPACITY"
RESOURCE_GROUP = "korenetprod"
NAMESPACE = "korenet-servicebus-premium"
TOPIC = "korenet-infrastructure-errors"
TARGET_MAX_SIZE_MIB = 5120
WRITABLE_TOPIC_PROPERTIES = (
    "autoDeleteOnIdle",
    "defaultMessageTimeToLive",
    "duplicateDetectionHistoryTimeWindow",
    "enableBatchedOperations",
    "enableExpress",
    "enablePartitioning",
    "maxMessageSizeInKilobytes",
    "requiresDuplicateDetection",
    "status",
    "supportOrdering",
)
SUBSCRIPTION_ID = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
ARM_API_VERSION = "2024-01-01"
ARM_SCOPE = "https://management.azure.com/.default"
TOPIC_RESOURCE_URL = (
    f"https://management.azure.com/subscriptions/{SUBSCRIPTION_ID}"
    f"/resourceGroups/{RESOURCE_GROUP}/providers/Microsoft.ServiceBus"
    f"/namespaces/{NAMESPACE}/topics/{TOPIC}?api-version={ARM_API_VERSION}"
)


class RunbookError(RuntimeError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "audit.topic.capacity.repair",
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
        ),
        flush=True,
    )


def arm_json(method: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    from azure.identity import DefaultAzureCredential

    token = DefaultAzureCredential().get_token(ARM_SCOPE).token
    payload = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(
        TOPIC_RESOURCE_URL,
        data=payload,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "x-ms-client-request-id": os.getenv("KORENET_CORRELATION_ID", ""),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            decoded = response.read().decode("utf-8")
            result = json.loads(decoded) if decoded else {}
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[-1500:]
        raise RunbookError(
            f"Azure ARM operation failed ({error.code}): {detail}"
        ) from error
    except urllib.error.URLError as error:
        raise RunbookError(f"Azure ARM operation failed: {error.reason}") from error
    if not isinstance(result, dict):
        raise RunbookError("Azure ARM operation returned a non-object response")
    return result


def validate_context() -> tuple[str, bool]:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("Runbook ID mismatch")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Confirmation phrase mismatch")
    try:
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("Invalid parameters JSON") from error
    if not isinstance(parameters, dict):
        raise RunbookError("Runbook parameters must be an object")
    if set(parameters) - {"executionIntentObject", "execute"}:
        raise RunbookError("Unexpected runbook parameters")
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "movesMoney": False,
        "setsCustomerVisible": False,
    }
    if parameters.get("executionIntentObject") != expected_intent:
        raise RunbookError("executionIntentObject mismatch")
    execute = parameters.get("execute", False)
    if not isinstance(execute, bool):
        raise RunbookError("execute must be a boolean")
    return correlation_id, execute


def get_topic() -> dict[str, Any]:
    resource = arm_json("GET")
    properties = resource.get("properties")
    if not isinstance(properties, dict):
        raise RunbookError("Canonical audit topic properties were not returned")
    return {"name": resource.get("name"), **properties}


def verify_capacity_headroom(topic: dict[str, Any], max_size_mib: int) -> int:
    current_size = topic.get("sizeInBytes")
    if type(current_size) is not int or current_size < 0:
        raise RunbookError("Canonical audit topic size is missing or invalid")
    headroom = max_size_mib * 1024 * 1024 - current_size
    if headroom <= 0:
        raise RunbookError(
            "Canonical audit topic has no capacity headroom; increasing to its "
            "existing maximum cannot repair publication. Reconcile durable consumer "
            "receipts through an approved recovery; do not purge queued evidence."
        )
    return headroom


def verify_topic(topic: dict[str, Any], expected_max_mib: int) -> dict[str, Any]:
    if topic.get("status") != "Active":
        raise RunbookError("Canonical audit topic is not Active")
    actual_max = int(topic.get("maxSizeInMegabytes", 0))
    if actual_max != expected_max_mib:
        raise RunbookError(
            f"Canonical audit topic max size is {actual_max} MiB, expected {expected_max_mib} MiB"
        )
    headroom = verify_capacity_headroom(topic, actual_max)
    return {
        "name": topic.get("name"),
        "status": topic.get("status"),
        "sizeInBytes": topic["sizeInBytes"],
        "maxSizeInMegabytes": actual_max,
        "headroomInBytes": headroom,
    }


def update_capacity(max_size_mib: int) -> None:
    current = arm_json("GET")
    current_properties = current.get("properties")
    if not isinstance(current_properties, dict):
        raise RunbookError("Canonical audit topic properties were not returned")
    properties = {
        key: current_properties[key]
        for key in WRITABLE_TOPIC_PROPERTIES
        if key in current_properties and current_properties[key] is not None
    }
    properties["maxSizeInMegabytes"] = max_size_mib
    arm_json("PUT", {"properties": properties})


def execute(correlation_id: str, apply: bool) -> dict[str, Any]:
    topic = get_topic()
    if topic.get("status") != "Active":
        raise RunbookError("Canonical audit topic is not Active")
    original_max = int(topic.get("maxSizeInMegabytes", 0))
    verify_capacity_headroom(topic, TARGET_MAX_SIZE_MIB)
    current_size = topic["sizeInBytes"]
    if original_max not in {1024, TARGET_MAX_SIZE_MIB}:
        raise RunbookError(f"Unexpected existing topic max size: {original_max} MiB")
    plan = {
        "resourceGroup": RESOURCE_GROUP,
        "namespace": NAMESPACE,
        "topic": TOPIC,
        "currentSizeInBytes": current_size,
        "currentMaxSizeInMegabytes": original_max,
        "targetMaxSizeInMegabytes": TARGET_MAX_SIZE_MIB,
        "messagesDeleted": False,
        "subscriptionsChanged": False,
    }
    if not apply:
        return {"mode": "DRY_RUN", "plan": plan}
    if original_max == TARGET_MAX_SIZE_MIB:
        return {
            "mode": "EXECUTE",
            "changed": False,
            "topic": verify_topic(topic, TARGET_MAX_SIZE_MIB),
            "plan": plan,
        }

    updated = False
    try:
        update_capacity(TARGET_MAX_SIZE_MIB)
        updated = True
        verified = verify_topic(get_topic(), TARGET_MAX_SIZE_MIB)
        return {"mode": "EXECUTE", "changed": True, "topic": verified, "plan": plan}
    except Exception:
        original_bytes = original_max * 1024 * 1024
        if updated and current_size <= original_bytes:
            update_capacity(original_max)
        raise


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    try:
        correlation_id, apply = validate_context()
        result = execute(correlation_id, apply)
        emit("COMPLETED", correlation_id, "Audit topic capacity reconciled", **result)
        return 0
    except Exception as error:
        emit("FAILED", correlation_id, str(error))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
