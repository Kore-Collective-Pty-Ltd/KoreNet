"""Fixed-topic Benjii Prime sender repair, invoked by the governed executor."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any

from rb_teams_approvals_messaging_repair_001 import RunbookError, arm_json

RUNBOOK_ID = "RB-BENJII-SENTINEL-EVENTS-SENDER-001"
REQUESTED_ACTION = "GRANT_BENJII_SENTINEL_EVENTS_SENDER"
SUBSCRIPTION_ID = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
RESOURCE_GROUP = "korenetprod"
PRINCIPAL_ID = "0706e7a9-0b17-4d66-b89e-77565c35d73f"
CLIENT_ID = "ed4346b6-f690-4a60-b290-b94f424d6d8c"
BASE_SCOPE = f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{RESOURCE_GROUP}"
IDENTITY_SCOPE = (
    f"{BASE_SCOPE}/providers/Microsoft.ManagedIdentity"
    "/userAssignedIdentities/korenet-fleet-wi-01"
)
TOPIC_SCOPE = (
    f"{BASE_SCOPE}/providers/Microsoft.ServiceBus"
    "/namespaces/korenet-servicebus-premium/topics/sentinel-events"
)
ROLE_ID = (
    f"/subscriptions/{SUBSCRIPTION_ID}/providers/Microsoft.Authorization"
    "/roleDefinitions/69a216fc-b8fb-44d8-bc22-1f3c2cd27a39"
)
ASSIGNMENT_SCOPE = (
    f"{TOPIC_SCOPE}/providers/Microsoft.Authorization"
    "/roleAssignments/1d2f9595-73c9-5a8b-915e-6d2c1dbce7e9"
)
ARM_BASE = "https://management.azure.com"
RBAC_API = "2022-04-01"


def validate_context() -> tuple[str, bool]:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    try:
        parsed = uuid.UUID(correlation_id)
    except ValueError as error:
        raise RunbookError("A UUID v4 correlation ID is required") from error
    if parsed.version != 4:
        raise RunbookError("A UUID v4 correlation ID is required")
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("Runbook ID mismatch")
    if (
        os.getenv("KORENET_CONFIRMATION_PHRASE")
        != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
    ):
        raise RunbookError("Confirmation phrase mismatch")
    try:
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("Invalid parameters JSON") from error
    if not isinstance(parameters, dict) or set(parameters) - {
        "executionIntentObject",
        "execute",
    }:
        raise RunbookError("Unexpected runbook parameters")
    if parameters.get("executionIntentObject") != {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "movesMoney": False,
        "setsCustomerVisible": False,
    }:
        raise RunbookError("executionIntentObject mismatch")
    apply = parameters.get("execute", False)
    if not isinstance(apply, bool):
        raise RunbookError("execute must be a boolean")
    return correlation_id, apply


def verify_assignment(resource: dict[str, Any] | None) -> None:
    if not resource or str(resource.get("id", "")).lower() != ASSIGNMENT_SCOPE.lower():
        raise RunbookError("Sender assignment resource ID mismatch or missing")
    properties = resource.get("properties")
    if not isinstance(properties, dict):
        raise RunbookError("Sender assignment properties missing")
    if (
        str(properties.get("principalId", "")).lower() != PRINCIPAL_ID.lower()
        or str(properties.get("roleDefinitionId", "")).lower() != ROLE_ID.lower()
        or str(properties.get("scope", "")).lower() != TOPIC_SCOPE.lower()
        or properties.get("principalType") != "ServicePrincipal"
        or properties.get("condition") not in (None, "")
    ):
        raise RunbookError("Sender assignment conflicts with approved scope")


def execute(correlation_id: str, apply: bool) -> dict[str, Any]:
    identity = arm_json("GET", f"{ARM_BASE}{IDENTITY_SCOPE}", "2023-01-31")
    properties = (identity or {}).get("properties", {})
    if (
        str((identity or {}).get("id", "")).lower() != IDENTITY_SCOPE.lower()
        or properties.get("principalId") != PRINCIPAL_ID
        or properties.get("clientId") != CLIENT_ID
    ):
        raise RunbookError("Existing Benjii workload identity mismatch")
    topic = arm_json("GET", f"{ARM_BASE}{TOPIC_SCOPE}", "2024-01-01")
    if (
        str((topic or {}).get("id", "")).lower() != TOPIC_SCOPE.lower()
        or (topic or {}).get("properties", {}).get("status") != "Active"
    ):
        raise RunbookError("Approved existing topic missing or inactive")
    assignment_url = f"{ARM_BASE}{ASSIGNMENT_SCOPE}"
    existing = arm_json("GET", assignment_url, RBAC_API, allow_not_found=True)
    if existing is not None:
        verify_assignment(existing)
    plan = {
        "topicScope": TOPIC_SCOPE,
        "principalId": PRINCIPAL_ID,
        "roleDefinitionId": ROLE_ID,
        "roleAssignmentId": ASSIGNMENT_SCOPE,
        "assignmentExists": existing is not None,
        "sharedFleetIdentity": True,
        "rollbackRequiresApprovedRevocation": True,
    }
    if not apply:
        return {"mode": "DRY_RUN", "plan": plan, "created": False}
    if existing is None:
        arm_json(
            "PUT",
            assignment_url,
            RBAC_API,
            {
                "properties": {
                    "principalId": PRINCIPAL_ID,
                    "principalType": "ServicePrincipal",
                    "roleDefinitionId": ROLE_ID,
                    "description": f"{RUNBOOK_ID}; correlationId={correlation_id}",
                },
            },
        )
    observed = arm_json("GET", assignment_url, RBAC_API)
    verify_assignment(observed)
    return {
        "mode": "EXECUTE",
        "plan": plan,
        "created": existing is None,
        "assignmentVerified": True,
        "dataPlanePublicationVerified": False,
    }


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    try:
        correlation_id, apply = validate_context()
        result = execute(correlation_id, apply)
        status, reason = "COMPLETED", "Sender assignment inspected"
        exit_code = 0
    except Exception as error:
        result = {
            "roleAssignmentId": ASSIGNMENT_SCOPE,
            "requiresStateReconciliation": True,
        }
        status, reason = "FAILED", str(error)
        exit_code = 1
    print(
        json.dumps(
            {
                "eventType": "benjii.sentinel.sender.repair",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": RUNBOOK_ID,
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "severity": "HIGH" if exit_code else "LOW",
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": False,
                **result,
            }
        ),
        flush=True,
    )
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
