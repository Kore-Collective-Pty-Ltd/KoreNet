#!/usr/bin/env python3
"""Reconcile the dedicated Teams approvals Service Bus subscription."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any


RUNBOOK_ID = "RB-TEAMS-APPROVALS-MESSAGING-REPAIR-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "RECONCILE_TEAMS_APPROVALS_MESSAGING"
RESOURCE_GROUP = "korenetprod"
NAMESPACE = "korenet-servicebus-premium"
TOPIC = "korenet-graph-events"
SUBSCRIPTION = "teams-approval-integration"
APPROVALS_PRINCIPAL_OBJECT_ID = "19dc8c12-c0f4-4c8c-ba62-8e8f14e0d0f1"
REQUIRED_ROLES = {
    "Azure Service Bus Data Receiver",
    "Azure Service Bus Data Sender",
}
SUBSCRIPTION_ID = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
ARM_SCOPE = "https://management.azure.com/.default"
SERVICE_BUS_API_VERSION = "2024-01-01"
RBAC_API_VERSION = "2022-04-01"
NAMESPACE_RESOURCE_ID = (
    f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{RESOURCE_GROUP}"
    f"/providers/Microsoft.ServiceBus/namespaces/{NAMESPACE}"
)
NAMESPACE_URL = f"https://management.azure.com{NAMESPACE_RESOURCE_ID}"
TOPIC_URL = f"{NAMESPACE_URL}/topics/{TOPIC}"
SUBSCRIPTION_URL = f"{TOPIC_URL}/subscriptions/{SUBSCRIPTION}"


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


def arm_json(
    method: str,
    resource_url: str,
    api_version: str,
    body: dict[str, Any] | None = None,
    *,
    allow_not_found: bool = False,
) -> dict[str, Any] | None:
    from azure.identity import DefaultAzureCredential

    token = DefaultAzureCredential().get_token(ARM_SCOPE).token
    separator = "&" if "?" in resource_url else "?"
    url = f"{resource_url}{separator}api-version={api_version}"
    payload = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(
        url,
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
            content = response.read().decode("utf-8")
            result = json.loads(content) if content else {}
    except urllib.error.HTTPError as error:
        if allow_not_found and error.code == 404:
            return None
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


def resource_properties(resource: dict[str, Any] | None, label: str) -> dict[str, Any]:
    if not resource:
        raise RunbookError(f"{label} is missing")
    properties = resource.get("properties")
    if not isinstance(properties, dict):
        raise RunbookError(f"{label} properties are missing")
    return {"name": resource.get("name"), **properties}


def namespace_scope(namespace: dict[str, Any]) -> str:
    resource_id = namespace.get("id")
    if not isinstance(resource_id, str) or not resource_id:
        raise RunbookError("Canonical Service Bus namespace resource ID is missing")
    return resource_id


def verify_principal_roles(scope: str) -> list[str]:
    encoded_filter = urllib.parse.quote(
        f"principalId eq '{APPROVALS_PRINCIPAL_OBJECT_ID}'"
    )
    result = arm_json(
        "GET",
        f"{NAMESPACE_URL}/providers/Microsoft.Authorization/roleAssignments?$filter={encoded_filter}",
        RBAC_API_VERSION,
    )
    role_ids = {
        str(item.get("properties", {}).get("roleDefinitionId", ""))
        .lower()
        .rsplit("/", 1)[-1]
        for item in (result or {}).get("value", [])
        if item.get("properties", {}).get("principalId")
        == APPROVALS_PRINCIPAL_OBJECT_ID
    }
    role_map = {
        "4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0": "Azure Service Bus Data Receiver",
        "69a216fc-b8fb-44d8-bc22-1f3c2cd27a39": "Azure Service Bus Data Sender",
        "090c5cfd-751d-490a-894a-3ce6f1109419": "Azure Service Bus Data Owner",
    }
    roles = sorted(role_map[role_id] for role_id in role_ids if role_id in role_map)
    missing = REQUIRED_ROLES - set(roles)
    if missing:
        raise RunbookError(
            f"Approvals Workload Identity is missing required roles: {sorted(missing)}"
        )
    return roles


def get_subscription() -> dict[str, Any] | None:
    resource = arm_json(
        "GET",
        SUBSCRIPTION_URL,
        SERVICE_BUS_API_VERSION,
        allow_not_found=True,
    )
    return (
        resource_properties(resource, "Dedicated Teams approvals subscription")
        if resource
        else None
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
    arm_json(
        "PUT",
        SUBSCRIPTION_URL,
        SERVICE_BUS_API_VERSION,
        {
            "properties": {
                "lockDuration": "PT1M",
                "maxDeliveryCount": 10,
                "deadLetteringOnFilterEvaluationExceptions": True,
            }
        },
    )


def delete_created_subscription() -> None:
    arm_json("DELETE", SUBSCRIPTION_URL, SERVICE_BUS_API_VERSION)


def execute(correlation_id: str, apply: bool) -> dict[str, Any]:
    namespace = arm_json("GET", NAMESPACE_URL, SERVICE_BUS_API_VERSION)
    namespace_properties = resource_properties(
        namespace, "Canonical Service Bus namespace"
    )
    if namespace_properties.get("status") != "Active":
        raise RunbookError("Canonical Service Bus namespace is not Active")
    scope = namespace_scope(namespace)
    resource_properties(
        arm_json("GET", TOPIC_URL, SERVICE_BUS_API_VERSION),
        "Canonical Teams graph topic",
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
        emit(
            "COMPLETED",
            correlation_id,
            "Teams approvals messaging reconciled",
            **result,
        )
        return 0
    except Exception as error:
        emit("FAILED", correlation_id, str(error))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
