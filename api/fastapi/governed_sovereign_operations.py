"""Start authenticated sovereign operations in the event-sourced BPM engine."""

from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID, uuid4

import httpx
from fastapi import HTTPException, Request

try:
    from .korenet_api_proxy import korenet_api_upstream
except ImportError:
    from korenet_api_proxy import korenet_api_upstream


_DEFINITION_LOCK = asyncio.Lock()


def _correlation_id(request: Request) -> str:
    candidate = request.headers.get("x-correlation-id", "")
    try:
        return str(UUID(candidate))
    except ValueError:
        return str(uuid4())


def _principal(request: Request) -> dict[str, Any]:
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, dict):
        raise HTTPException(
            status_code=401,
            detail={"error": "authenticated_principal_required"},
        )
    return principal


def _workflow_category(operation: str) -> str:
    normalized = operation.lower()
    categories = (
        ("settlement", ("settlement", "swap", "dvp", "htlc", "gfo")),
        ("ledger", ("ledger", "finality", "epoch")),
        ("banking", ("bank", "nostro", "pasa", "payshap", "corridor")),
        ("topology", ("topology", "mesh", "bridge", "ull", "broadcast")),
        ("identity", ("identity", "passport", "lick", "sovereignty", "assert")),
        ("platform", ("platform", "genesis", "hydrate", "activate", "task")),
        ("communications", ("teams", "service-bus", "correspondent")),
    )
    for category, terms in categories:
        if any(term in normalized for term in terms):
            return category
    return "sovereign"


async def _bpm_call(
    request: Request,
    method: str,
    path: str,
    correlation_id: str,
    body: dict[str, Any] | None = None,
) -> Any:
    headers = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in {"host", "content-length"}
    }
    headers["x-correlation-id"] = correlation_id
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.request(
                method,
                f"{korenet_api_upstream()}{path}",
                headers=headers,
                json=body,
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=503,
            detail={"error": "bpm_unreachable", "message": str(exc)},
        ) from exc
    if response.status_code >= 400:
        raise HTTPException(
            status_code=response.status_code,
            detail={
                "error": "bpm_request_failed",
                "path": path,
                "upstreamStatus": response.status_code,
                "body": response.text[:500],
            },
        )
    try:
        return response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=503,
            detail={"error": "bpm_response_malformed", "path": path},
        ) from exc


def _definition_name(category: str) -> str:
    return f"Sovereign {category.title()} Operation v1"


async def _ensure_bpm_definition(
    request: Request,
    correlation_id: str,
    category: str,
) -> str:
    name = _definition_name(category)
    async with _DEFINITION_LOCK:
        definitions = await _bpm_call(
            request,
            "GET",
            "/api/v1/bpm/definitions",
            correlation_id,
        )
        for definition in definitions.get("definitions", []):
            if definition.get("name") == name:
                return str(definition["definition_id"])
        created = await _bpm_call(
            request,
            "POST",
            "/api/v1/bpm/definitions",
            correlation_id,
            {
                "name": name,
                "description": (
                    f"Authenticated {category} workflow. Approval and execution "
                    "decisions are BPM transitions; HTTP never invokes a runbook."
                ),
                "states": [
                    "submitted",
                    "validation",
                    "approval_pending",
                    "approved",
                    "rejected",
                    "completed",
                ],
                "initial_state": "submitted",
                "terminal_states": ["rejected", "completed"],
                "transitions": [
                    {
                        "from_state": "submitted",
                        "to_state": "validation",
                        "requires_approval": False,
                    },
                    {
                        "from_state": "validation",
                        "to_state": "approval_pending",
                        "requires_approval": False,
                    },
                    {
                        "from_state": "approval_pending",
                        "to_state": "approved",
                        "requires_approval": True,
                    },
                    {
                        "from_state": "approval_pending",
                        "to_state": "rejected",
                        "requires_approval": True,
                    },
                    {
                        "from_state": "approved",
                        "to_state": "completed",
                        "requires_approval": False,
                    },
                ],
            },
        )
        return str(created["definition_id"])


async def handle_sovereign_operation(
    operation: str,
    payload: dict[str, Any],
    request: Request,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    principal = _principal(request)
    correlation_id = correlation_id or _correlation_id(request)
    category = _workflow_category(operation)
    definition_id = await _ensure_bpm_definition(
        request,
        correlation_id,
        category,
    )
    instance = await _bpm_call(
        request,
        "POST",
        "/api/v1/bpm/instances",
        correlation_id,
        {
            "definition_id": definition_id,
            "subject": f"{category.title()} operation: {operation}"[:200],
            "context": {
                "operation": operation,
                "category": category,
                "intent": payload,
                "pathParameters": dict(request.path_params),
                "correlationId": correlation_id,
                "requestedBy": principal.get("username") or principal.get("user_id"),
                "authMethod": principal.get("auth_method"),
                "requestChannel": "agent"
                if principal.get("auth_method") in {"lick", "entra_federated"}
                else "interface",
            },
        },
    )
    return {
        "success": True,
        "eventType": "sovereign.operation.bpm.started",
        "correlationId": correlation_id,
        "operation": operation,
        "category": category,
        "disposition": "BPM_PROCESS_STARTED",
        "executed": False,
        "workflow": instance,
    }
