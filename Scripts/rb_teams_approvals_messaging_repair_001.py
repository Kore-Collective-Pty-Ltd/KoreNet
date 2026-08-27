#!/usr/bin/env python3
"""Reconcile the dedicated Teams approvals Service Bus subscription."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from typing import Any


RUNBOOK_ID = "RB-TEAMS-APPROVALS-MESSAGING-REPAIR-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "RECONCILE_TEAMS_APPROVALS_MESSAGING"
RESOURCE_GROUP = "korenetprod"
NAMESPACE = "korenet-servicebus"
TOPIC = "korenet-graph-events"
SUBSCRIPTION = "teams-approval-integration"
APPROVALS_PRINCIPAL_OBJECT_ID = "19dc8c12-c0f4-4c8c-ba62-8e8f14e0d0f1"
REQUIRED_ROLES = {
    "Azure Service Bus Data Receiver",
    "Azure Service Bus Data Sender",
}


class RunbookError(RuntimeError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "teams.approvals.messaging.repair",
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


def run(arguments: list[str]) -> subprocess.CompletedProcess[str]:
    executable = shutil.which(arguments[0]) or arguments[0]
    return subprocess.run(
        [executable, *arguments[1:]],
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )


def az_json(arguments: list[str], *, allow_not_found: bool = False) -> Any:
    result = run(["az", *arguments, "--output", "json"])
    output = (result.stderr or result.stdout or "").strip()
    if allow_not_found and result.returncode != 0 and (
        "could not be found" in output.lower()
        or "not found" in output.lower()
        or "does not exist" in output.lower()
    ):
        return None
    if result.returncode != 0:
        raise RunbookError(f"Azure operation failed: {output[-1500:]}")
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
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise RunbookError("executionIntentObject is required")
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "movesMoney": False,
        "setsCustomerVisible": True,
    }
    if intent != expected_intent:
        raise RunbookError("executionIntentObject mismatch")
    execute = parameters.get("execute", False)
    if not isinstance(execute, bool):
        raise RunbookError("execute must be a boolean")
    return correlation_id, execute


def namespace_scope(namespace: dict[str, Any]) -> str:
    resource_id = namespace.get("id")
    if not isinstance(resource_id, str) or not resource_id:
        raise RunbookError("Canonical Service Bus namespace resource ID is missing")
    return resource_id


def verify_principal_roles(scope: str) -> list[str]:
    assignments = az_json(
        [
            "role",
            "assignment",
            "list",
            "--assignee-object-id",
            APPROVALS_PRINCIPAL_OBJECT_ID,
            "--scope",
            scope,
            "--include-inherited",
        ]
    )
    roles = sorted(
        {
            assignment.get("roleDefinitionName")
            for assignment in assignments or []
            if isinstance(assignment, dict)
            and isinstance(assignment.get("roleDefinitionName"), str)
        }
    )
    missing = REQUIRED_ROLES - set(roles)
    if missing:
        raise RunbookError(
            f"Approvals Workload Identity is missing required roles: {sorted(missing)}"
        )
    return roles


def get_subscription() -> dict[str, Any] | None:
    return az_json(
        [
            "servicebus",
            "topic",
            "subscription",
            "show",
            "--resource-group",
            RESOURCE_GROUP,
            "--namespace-name",
            NAMESPACE,
            "--topic-name",
            TOPIC,
            "--name",
            SUBSCRIPTION,
        ],
        allow_not_found=True,
    )


def verify_subscription(subscription: dict[str, Any] | None) -> dict[str, Any]:
    if not subscription:
        raise RunbookError("Dedicated Teams approvals subscription is missing")
    if subscription.get("status") != "Active":
        raise RunbookError("Dedicated Teams approvals subscription is not Active")
    if int(subscription.get("maxDeliveryCount", 0)) != 10:
        raise RunbookError("Dedicated Teams approvals maxDeliveryCount must be 10")
    return {
        "name": subscription.get("name"),
        "status": subscription.get("status"),
        "lockDuration": subscription.get("lockDuration"),
        "maxDeliveryCount": subscription.get("maxDeliveryCount"),
    }


def create_subscription() -> None:
    az_json(
        [
            "servicebus",
            "topic",
            "subscription",
            "create",
            "--resource-group",
            RESOURCE_GROUP,
            "--namespace-name",
            NAMESPACE,
            "--topic-name",
            TOPIC,
            "--name",
            SUBSCRIPTION,
            "--lock-duration",
            "PT1M",
            "--max-delivery-count",
            "10",
            "--enable-dead-lettering-on-filter-evaluation-exceptions",
            "true",
        ]
    )


def delete_created_subscription() -> None:
    result = run(
        [
            "az",
            "servicebus",
            "topic",
            "subscription",
            "delete",
            "--resource-group",
            RESOURCE_GROUP,
            "--namespace-name",
            NAMESPACE,
            "--topic-name",
            TOPIC,
            "--name",
            SUBSCRIPTION,
        ]
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()[-1500:]
        raise RunbookError(f"Subscription rollback failed: {detail}")


def execute(correlation_id: str, apply: bool) -> dict[str, Any]:
    namespace = az_json(
        [
            "servicebus",
            "namespace",
            "show",
            "--resource-group",
            RESOURCE_GROUP,
            "--name",
            NAMESPACE,
        ]
    )
    if namespace.get("status") != "Active":
        raise RunbookError("Canonical Service Bus namespace is not Active")
    scope = namespace_scope(namespace)
    az_json(
        [
            "servicebus",
            "topic",
            "show",
            "--resource-group",
            RESOURCE_GROUP,
            "--namespace-name",
            NAMESPACE,
            "--name",
            TOPIC,
        ]
    )
    roles = verify_principal_roles(scope)
    existing = get_subscription()
    plan = {
        "resourceGroup": RESOURCE_GROUP,
        "namespace": NAMESPACE,
        "topic": TOPIC,
        "subscription": SUBSCRIPTION,
        "approvalsPrincipalObjectId": APPROVALS_PRINCIPAL_OBJECT_ID,
        "principalRoles": roles,
        "subscriptionExists": existing is not None,
        "secretValuesRead": False,
        "secretValuesWritten": False,
    }
    if not apply:
        return {"mode": "DRY_RUN", "plan": plan}
    created = False
    try:
        if existing is None:
            create_subscription()
            created = True
        verified = verify_subscription(get_subscription())
        return {
            "mode": "EXECUTE",
            "created": created,
            "subscription": verified,
            "plan": plan,
        }
    except Exception:
        if created:
            delete_created_subscription()
        raise


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    try:
        correlation_id, apply = validate_context()
        result = execute(correlation_id, apply)
        emit("COMPLETED", correlation_id, "Teams approvals messaging reconciled", **result)
        return 0
    except Exception as error:
        emit("FAILED", correlation_id, str(error))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())