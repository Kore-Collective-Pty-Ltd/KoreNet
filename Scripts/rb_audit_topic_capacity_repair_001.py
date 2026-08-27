#!/usr/bin/env python3
"""Expand the fixed KoreNet infrastructure audit topic without deleting messages."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-AUDIT-TOPIC-CAPACITY-REPAIR-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "EXPAND_INFRASTRUCTURE_AUDIT_TOPIC_CAPACITY"
RESOURCE_GROUP = "korenetprod"
NAMESPACE = "korenet-servicebus"
TOPIC = "korenet-infrastructure-errors"
TARGET_MAX_SIZE_MIB = 5120


class RunbookError(RuntimeError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(json.dumps({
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
    }, indent=2), flush=True)


def run(arguments: list[str]) -> subprocess.CompletedProcess[str]:
    executable = shutil.which(arguments[0]) or arguments[0]
    return subprocess.run(
        [executable, *arguments[1:]], capture_output=True, text=True, timeout=180, check=False
    )


def az_json(arguments: list[str]) -> Any:
    result = run(["az", *arguments, "--output", "json"])
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()[-1500:]
        raise RunbookError(f"Azure operation failed: {detail}")
    return json.loads(result.stdout) if result.stdout.strip() else None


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
    topic = az_json([
        "servicebus", "topic", "show",
        "--resource-group", RESOURCE_GROUP,
        "--namespace-name", NAMESPACE,
        "--name", TOPIC,
    ])
    if not isinstance(topic, dict):
        raise RunbookError("Canonical audit topic was not returned")
    return topic


def verify_topic(topic: dict[str, Any], expected_max_mib: int) -> dict[str, Any]:
    if topic.get("status") != "Active":
        raise RunbookError("Canonical audit topic is not Active")
    actual_max = int(topic.get("maxSizeInMegabytes", 0))
    if actual_max != expected_max_mib:
        raise RunbookError(
            f"Canonical audit topic max size is {actual_max} MiB, expected {expected_max_mib} MiB"
        )
    return {
        "name": topic.get("name"),
        "status": topic.get("status"),
        "sizeInBytes": int(topic.get("sizeInBytes", 0)),
        "maxSizeInMegabytes": actual_max,
    }


def update_capacity(max_size_mib: int) -> None:
    az_json([
        "servicebus", "topic", "update",
        "--resource-group", RESOURCE_GROUP,
        "--namespace-name", NAMESPACE,
        "--name", TOPIC,
        "--max-size", str(max_size_mib),
    ])


def execute(correlation_id: str, apply: bool) -> dict[str, Any]:
    topic = get_topic()
    if topic.get("status") != "Active":
        raise RunbookError("Canonical audit topic is not Active")
    original_max = int(topic.get("maxSizeInMegabytes", 0))
    current_size = int(topic.get("sizeInBytes", 0))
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
        return {"mode": "EXECUTE", "changed": False, "topic": verify_topic(topic, TARGET_MAX_SIZE_MIB), "plan": plan}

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
