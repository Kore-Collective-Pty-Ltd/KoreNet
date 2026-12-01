"""Universal Microsoft 365 approval endpoints for fleet agents.

These are the plugin-facing surfaces the declarative agents (Benjii Prime,
General Benjii, Bryan Fury, KoreNet Prime, ...) call. They forward to the
authoritative approval engine in Teams.Integration.Module and mirror durable
state into the existing MSSQL scaffold data-access layer so workflows survive
chat closures and agent restarts.

Responses are shaped for Copilot rendering — a summary projection, never raw
engine payloads.
"""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException

from korenet_infrastructure.middleware.auth_middleware import (
    agent_plugin_auth_dependency,
)
from korenet_infrastructure.services import m365_approval_client as engine
from korenet_infrastructure.services.m365_approval_client import (
    M365ApprovalClientError,
    M365ApprovalNotConfiguredError,
)
from korenet_infrastructure.services.scaffold_persistence import (
    ScaffoldPersistedDict,
)

logger = logging.getLogger("korenet.api.m365_approvals")

m365_approvals_router = APIRouter()

@dataclass
class M365ApprovalMirrorRecord:
    """Durable approval mirror row in the MSSQL scaffold store."""

    item_id: str = ""
    status: str = ""
    title: str = ""
    configurationId: str = ""
    environment: str = ""
    approvalType: str = ""
    correlationId: str = ""
    requestHash: str = ""
    updatedAt: str = ""


# Durable MSSQL mirror (scaffold data-access layer): approval record keyed by
# reference; survives pod restarts and chat closures.
_mirror: ScaffoldPersistedDict[M365ApprovalMirrorRecord] = ScaffoldPersistedDict(
    "m365-approval-requests", M365ApprovalMirrorRecord
)

_VALID_TYPES = {
    "single", "sequential", "parallel", "fourEyes", "multiStage", "delegated",
    "conditional", "treasuryAuthorization", "productionConfiguration",
    "bankingOperation", "settlementAuthorization", "sovereignGovernance",
    "emergencyChange",
}
_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")


def _publish_error(correlation_id: str, agent_id: str, error_code: str, component: str) -> None:
    try:
        from korenet_infrastructure.middleware.event_bus_singleton import _publish
        _publish(
            "korenet-infrastructure-errors",
            {
                "id": f"err-{uuid.uuid4().hex}",
                "type": "agent.error",
                "ts": datetime.now(timezone.utc).isoformat(),
                "correlationId": correlation_id,
                "agentId": agent_id or "agent-fleet",
                "schemaVersion": 1,
                "topic": "korenet-infrastructure-errors",
                "errorCode": error_code,
                "component": component,
                "severity": "error",
            },
        )
    except Exception:  # noqa: BLE001 - error reporting must never mask the failure
        logger.error("EventBus publish failed for %s", error_code)


def _engine_call(correlation_id: str, agent_id: str, fn, *args) -> Dict[str, Any]:
    try:
        return fn(*args)
    except M365ApprovalNotConfiguredError as exc:
        _publish_error(correlation_id, agent_id, "M365_APPROVAL_NOT_CONFIGURED", "m365-approvals")
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except M365ApprovalClientError as exc:
        _publish_error(correlation_id, agent_id, "M365_APPROVAL_ENGINE_FAILED", "m365-approvals")
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


def _project(engine_request: Dict[str, Any]) -> Dict[str, Any]:
    """Copilot-facing projection — summary only, never raw engine internals."""
    stages: List[Dict[str, Any]] = engine_request.get("stages") or []
    active = next((s for s in stages if s.get("statusString") == "ACTIVE"), None)
    deliveries = engine_request.get("deliveries") or []
    delivery = next((d for d in deliveries if d.get("delivered")), {})
    deep_link = engine_request.get("teamsDeepLink") or delivery.get("webUrl")
    return {
        "approvalId": engine_request.get("id"),
        "reference": engine_request.get("reference"),
        "title": engine_request.get("title"),
        "configurationId": engine_request.get("configurationId"),
        "environment": engine_request.get("environment"),
        "approvalType": engine_request.get("approvalType"),
        "fourEyesRequired": engine_request.get("fourEyesRequired"),
        "status": engine_request.get("statusString"),
        "currentStage": (
            {
                "index": (active or {}).get("index", engine_request.get("currentStageIndex")),
                "name": (active or {}).get("name"),
                "pendingApprovers": (active or {}).get("pendingApproverNames") or [],
            }
            if engine_request.get("statusString") == "PENDING"
            else None
        ),
        "stages": [
            {
                "index": s.get("index"),
                "name": s.get("name"),
                "status": s.get("statusString"),
                "pendingApprovers": s.get("pendingApproverNames") or [],
            }
            for s in stages
        ],
        "teamsDelivery": {
            "delivered": bool(delivery.get("delivered") or deep_link),
            "messageId": delivery.get("messageId"),
            "webUrl": delivery.get("webUrl"),
            "channelId": delivery.get("channelId"),
        },
        "teamsDeepLink": deep_link,
        "resumeToken": engine_request.get("resumeToken"),
        "audit": {
            "requestHash": engine_request.get("requestHash"),
            "auditHeadHash": engine_request.get("auditHeadHash"),
        },
        "correlationId": engine_request.get("correlationId"),
        "createdAt": engine_request.get("createdAt"),
        "expiresAt": engine_request.get("expiresAt"),
        "completedAt": engine_request.get("completedAt"),
        "finalStatusReason": engine_request.get("finalStatusReason"),
        "deliveryError": next((d.get("error") for d in deliveries if d.get("error")), None),
    }


def _mirror_write(reference: str, projection: Dict[str, Any]) -> None:
    try:
        _mirror[reference] = M365ApprovalMirrorRecord(
            item_id=reference,
            status=projection.get("status") or "",
            title=projection.get("title") or "",
            configurationId=projection.get("configurationId") or "",
            environment=projection.get("environment") or "",
            approvalType=projection.get("approvalType") or "",
            correlationId=projection.get("correlationId") or "",
            requestHash=(projection.get("audit") or {}).get("requestHash") or "",
            updatedAt=datetime.now(timezone.utc).isoformat(),
        )
    except Exception:  # noqa: BLE001 - mirror must never break the workflow
        logger.warning("M365 approval mirror write failed for %s", reference)


@m365_approvals_router.post(
    "/api/v1/m365-approvals",
    dependencies=[Depends(agent_plugin_auth_dependency)],
)
async def create_m365_approval(payload: Dict[str, Any] = Body(default_factory=dict)):
    """Create a universal approval; returns a Copilot-renderable summary."""
    correlation_id = str(payload.get("correlationId") or "").strip()
    try:
        uuid.UUID(correlation_id)
    except (ValueError, AttributeError):
        raise HTTPException(status_code=400, detail="correlationId must be a UUID") from None

    agent_id = str(payload.get("agentId") or "").strip()
    title = str(payload.get("title") or "").strip()
    configuration_id = str(payload.get("configurationId") or "").strip()
    environment = str(payload.get("environment") or "").strip().upper()
    approval_type = str(payload.get("approvalType") or "sequential").strip()
    if not agent_id:
        raise HTTPException(status_code=400, detail="agentId is required")
    if not title:
        raise HTTPException(status_code=400, detail="title is required")
    if not configuration_id:
        raise HTTPException(status_code=400, detail="configurationId is required")
    if environment not in {"DEVELOPMENT", "STAGING", "UAT", "PRODUCTION"}:
        raise HTTPException(status_code=400, detail="environment must be DEVELOPMENT, STAGING, UAT or PRODUCTION")
    if approval_type not in _VALID_TYPES:
        raise HTTPException(status_code=400, detail=f"approvalType must be one of {sorted(_VALID_TYPES)}")
    config_hash = payload.get("configurationSha256")
    if config_hash is not None and not _SHA256_RE.match(str(config_hash)):
        raise HTTPException(status_code=400, detail="configurationSha256 must be 64 hex characters")

    stages = payload.get("stages") or []
    if not isinstance(stages, list) or not stages:
        approver = str(payload.get("primaryApprover") or "").strip()
        approver_id = str(payload.get("primaryApproverAadId") or "").strip()
        if not approver_id:
            raise HTTPException(status_code=400, detail="stages or primaryApproverAadId is required")
        stages = [{
            "name": "Primary approval",
            "mode": "all",
            "approvers": [{"aadId": approver_id, "displayName": approver or approver_id}],
        }]
    if bool(payload.get("fourEyesRequired")) and len(stages) == 1:
        second = payload.get("secondApproverAadId")
        if second and all(
            str(a.get("aadId")) != str(second)
            for a in stages[0].get("approvers", [])
        ):
            stages.append({
                "name": "Second pair of eyes",
                "mode": "all",
                "approvers": [{
                    "aadId": str(second),
                    "displayName": str(payload.get("secondApprover") or second),
                }],
            })

    spec = {
        "title": title,
        "details": payload.get("details"),
        "configurationId": configuration_id,
        "configurationSha256": config_hash,
        "environment": environment,
        "approvalType": approval_type,
        "fourEyesRequired": bool(payload.get("fourEyesRequired")),
        "requestingAgentId": agent_id,
        "requestingAgentName": payload.get("requestingAgentName"),
        "requestedByAadId": str(payload.get("requestedByAadId") or "0" * 8 + "-0000-4000-8000-000000000000"),
        "requestedByDisplayName": str(payload.get("requestedByDisplayName") or agent_id),
        "dedupKey": payload.get("dedupKey") or correlation_id,
        "stages": stages,
        "correlationId": correlation_id,
        "causationId": payload.get("causationId"),
        "expiresInMinutes": payload.get("expiresInMinutes"),
        "conversation": payload.get("conversation"),
    }
    result = _engine_call(correlation_id, agent_id, engine.create_approval, spec, correlation_id)
    projection = _project(result)
    if projection["reference"]:
        _mirror_write(projection["reference"], projection)
    return projection


@m365_approvals_router.get(
    "/api/v1/m365-approvals/{id_or_reference}",
    dependencies=[Depends(agent_plugin_auth_dependency)],
)
async def get_m365_approval(id_or_reference: str):
    """Poll approval workflow state by id or KAPR reference."""
    correlation_id = str(uuid.uuid4())
    result = _engine_call(correlation_id, "", engine.get_approval, id_or_reference, correlation_id)
    projection = _project(result)
    if projection["reference"]:
        _mirror_write(projection["reference"], projection)
    return projection


@m365_approvals_router.post(
    "/api/v1/m365-approvals/{id_or_reference}/revoke",
    dependencies=[Depends(agent_plugin_auth_dependency)],
)
async def revoke_m365_approval(id_or_reference: str, payload: Dict[str, Any] = Body(default_factory=dict)):
    """Revoke a pending approval (requester or requesting agent only)."""
    correlation_id = str(payload.get("correlationId") or uuid.uuid4())
    reason = str(payload.get("reason") or "Revoked by requesting agent")
    result = _engine_call(
        correlation_id,
        str(payload.get("agentId") or ""),
        engine.revoke_approval, id_or_reference, reason, correlation_id,
    )
    projection = _project(result)
    if projection["reference"]:
        _mirror_write(projection["reference"], projection)
    return projection


@m365_approvals_router.get(
    "/api/v1/m365-approvals/{id_or_reference}/audit",
    dependencies=[Depends(agent_plugin_auth_dependency)],
)
async def get_m365_approval_audit(id_or_reference: str):
    """Fetch the hash-chained, cryptographically verifiable audit trail."""
    correlation_id = str(uuid.uuid4())
    return _engine_call(correlation_id, "", engine.get_audit, id_or_reference, correlation_id)
