"""KORENET-UNIFIED-PRODUCTION-001 observe-only evaluation router.

Exposes the unified production configuration evaluator
(:mod:`korenet_infrastructure.api.unified_production`) over HTTP:

    GET  /api/korenet/unified-production/health
    GET  /api/korenet/unified-production/posture
    GET  /api/korenet/unified-production/omega
    GET  /api/korenet/unified-production/runbooks
    GET  /api/korenet/unified-production/error-routes/{category}
    POST /api/korenet/unified-production/events/validate
    POST /api/korenet/unified-production/errors/validate
    POST /api/korenet/unified-production/money-movement/evaluate
    POST /api/korenet/unified-production/release-gate/evaluate

Every endpoint is OBSERVE-ONLY: they evaluate the persisted configuration and
report verdicts. Nothing here executes payments, settlement, vault movement,
card mutation, or runbooks — and no response ever implies production
authorization (``prohibitConfigurationFromImplyingAuthorization: true``).
Real go-live remains human/PNR-armed via the existing KCM1 go-live gate.

Fail-closed: an unloadable configuration is HTTP 503; unknown KCM1/error
categories or malformed payloads are structured errors routed to the mapped
Service Bus error topic — never synthetic success, never silent fallback.
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel, Field

from korenet_infrastructure.api._sovereign_gate import (
    emit_error_event,
    lick_sign,
)
from korenet_infrastructure.api.unified_production import (
    UnifiedProductionConfig,
    UnifiedProductionError,
    default_config_path,
    load_configuration,
)

unified_production_router = APIRouter(
    prefix="/api/korenet/unified-production",
    tags=["Unified Production"],
)

_SOURCE = "KoreNet.API.unified-production"

_config_cache: Optional[UnifiedProductionConfig] = None


def _config(correlation_id: str) -> UnifiedProductionConfig:
    """Load the persisted configuration (cached). Fail-closed: unloadable
    configuration is a real infrastructure error, never a default object."""
    global _config_cache
    if _config_cache is not None:
        return _config_cache
    try:
        _config_cache = UnifiedProductionConfig(load_configuration(default_config_path()))
    except UnifiedProductionError as exc:
        event = emit_error_event(
            code="UNIFIED_PRODUCTION_CONFIG_UNAVAILABLE",
            message=f"unified production configuration failed to load: {exc}",
            category="infrastructure",
            correlation_id=correlation_id,
            source=_SOURCE,
            severity="CRITICAL",
        )
        raise HTTPException(status_code=503, detail=event["error"]) from exc
    return _config_cache


def _correlation_id(supplied: Optional[str]) -> str:
    return supplied or f"UNIFIED-PROD-{uuid.uuid4().hex[:12].upper()}"


def _fail_closed(
    exc: UnifiedProductionError,
    *,
    code: str,
    correlation_id: str,
    status_code: int = 422,
) -> HTTPException:
    event = emit_error_event(
        code=code,
        message=str(exc),
        category="infrastructure",
        correlation_id=correlation_id,
        source=_SOURCE,
        severity="HIGH",
    )
    return HTTPException(status_code=status_code, detail=event["error"])


def _signed(response: Dict[str, Any]) -> Dict[str, Any]:
    signature = lick_sign(response)
    if signature:
        response["lick"] = signature
    return response


class EventValidationRequest(BaseModel):
    event: Dict[str, Any]
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")

    model_config = {"populate_by_name": True}


class ErrorValidationRequest(BaseModel):
    error: Dict[str, Any]
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")

    model_config = {"populate_by_name": True}


class MoneyMovementRequest(BaseModel):
    requirementResults: Dict[str, bool] = Field(
        default_factory=dict, alias="requirement_results"
    )
    exceptions: List[str] = Field(default_factory=list)
    statusKnown: bool = Field(default=True, alias="status_known")
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")

    model_config = {"populate_by_name": True}


class ReleaseGateRequest(BaseModel):
    satisfied: List[str] = Field(default_factory=list)
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")

    model_config = {"populate_by_name": True}


@unified_production_router.get("/health")
async def unified_production_health() -> Dict[str, Any]:
    return {
        "success": True,
        "service": "unified-production",
        "configurationId": "KORENET-UNIFIED-PRODUCTION-001",
        "mode": "OBSERVE_ONLY",
        "gate": "none (evaluations only; movement remains human/PNR-armed)",
    }


@unified_production_router.get("/posture")
async def unified_production_posture() -> Dict[str, Any]:
    """Configuration posture summary — observed state, never a claim of
    authorization or verification."""
    cid = _correlation_id(None)
    cfg = _config(cid)
    prod = cfg.section("production")
    gate = cfg.section("productionReleaseGate")
    response = {
        "success": True,
        "configurationId": "KORENET-UNIFIED-PRODUCTION-001",
        "environment": prod.get("operatingState"),
        "production": {
            "configured": bool(prod.get("configured", False)),
            "verified": bool(prod.get("verified", False)),
            "authorized": cfg.production_authorized(),
            "applications": prod.get("applications") or {},
        },
        "omega": cfg.omega_status().as_dict(),
        "releaseGate": {
            "status": gate.get("status"),
            "requirementCount": len(cfg.release_gate_requirements()),
        },
        "note": "configuration is not authorization",
        "correlationId": cid,
    }
    return _signed(response)


@unified_production_router.get("/omega")
async def unified_production_omega() -> Dict[str, Any]:
    """OMEGA capability posture and the MQSTA orchestration sequence."""
    cid = _correlation_id(None)
    cfg = _config(cid)
    response = {
        "success": True,
        "status": cfg.omega_status().as_dict(),
        "orchestrationSequence": [
            list(step) for step in cfg.orchestration_sequence()
        ],
        "danglingReferences": list(cfg.orchestration_integrity()),
        "correlationId": cid,
    }
    return _signed(response)


@unified_production_router.get("/runbooks")
async def unified_production_runbooks() -> Dict[str, Any]:
    """The declared runbook index plus rollback/incident triggers."""
    cid = _correlation_id(None)
    cfg = _config(cid)
    response = {
        "success": True,
        "index": dict(cfg.runbook_index()),
        "rollbackTriggers": list(
            cfg.section("runbooks").get("rollbackTriggers") or ()
        ),
        "securityIncidentTriggers": list(
            cfg.section("runbooks").get("securityIncidentTriggers") or ()
        ),
        "rollbackActions": list(cfg.rollback_actions()),
        "correlationId": cid,
    }
    return _signed(response)


@unified_production_router.get("/error-routes/{category}")
async def unified_production_error_route(category: str) -> Dict[str, Any]:
    cid = _correlation_id(None)
    cfg = _config(cid)
    try:
        route = cfg.error_route(category.upper())
    except UnifiedProductionError as exc:
        raise _fail_closed(
            exc,
            code="UNIFIED_PRODUCTION_UNKNOWN_ERROR_CATEGORY",
            correlation_id=cid,
        ) from exc
    return {"success": True, "category": category.upper(), "route": route}


@unified_production_router.post("/events/validate")
async def unified_production_validate_event(
    body: EventValidationRequest = Body(...),
) -> Dict[str, Any]:
    """Validate an event envelope against the eventContract; when valid also
    resolves the KCM1 presentation route for source+status."""
    cid = _correlation_id(body.correlationId)
    cfg = _config(cid)
    validation = cfg.validate_event(body.event)
    response: Dict[str, Any] = {
        "success": True,
        "validation": validation.as_dict(),
        "correlationId": cid,
    }
    if validation.valid:
        try:
            response["kcm1Route"] = cfg.kcm1_route(
                str(body.event["source"]), str(body.event["status"])
            )
        except UnifiedProductionError as exc:
            raise _fail_closed(
                exc,
                code="UNIFIED_PRODUCTION_KCM1_ROUTE_FAILURE",
                correlation_id=cid,
            ) from exc
    return _signed(response)


@unified_production_router.post("/errors/validate")
async def unified_production_validate_error(
    body: ErrorValidationRequest = Body(...),
) -> Dict[str, Any]:
    """Validate an error envelope and return the sanitized form — the only
    representation permitted on EventBus / Teams / logs."""
    cid = _correlation_id(body.correlationId)
    cfg = _config(cid)
    validation = cfg.validate_error_event(body.error)
    try:
        sanitized = cfg.sanitize_error(body.error)
    except UnifiedProductionError as exc:
        raise _fail_closed(
            exc,
            code="UNIFIED_PRODUCTION_ERROR_SANITIZE_FAILURE",
            correlation_id=cid,
        ) from exc
    response = {
        "success": True,
        "validation": validation.as_dict(),
        "sanitized": sanitized,
        "correlationId": cid,
    }
    return _signed(response)


@unified_production_router.post("/money-movement/evaluate")
async def unified_production_evaluate_money_movement(
    body: MoneyMovementRequest = Body(default_factory=MoneyMovementRequest),
) -> Dict[str, Any]:
    """Evaluate the straight-through release rule for one transaction.

    The verdict is advisory: RELEASE means *eligible* under the configuration —
    real movement remains human/PNR-armed. HOLD/FREEZE scope to the affected
    transaction/account/card only, per the release gate policy.
    """
    cid = _correlation_id(body.correlationId)
    cfg = _config(cid)
    verdict = cfg.evaluate_money_movement(
        requirement_results=body.requirementResults,
        exceptions=body.exceptions,
        status_known=body.statusKnown,
        correlation_id=cid,
    )
    response = {
        "success": True,
        "verdict": verdict.as_dict(),
        "correlationId": cid,
    }
    return _signed(response)


@unified_production_router.post("/release-gate/evaluate")
async def unified_production_evaluate_release_gate(
    body: ReleaseGateRequest = Body(default_factory=ReleaseGateRequest),
) -> Dict[str, Any]:
    """Evaluate the CONDITIONAL production release gate against a supplied set
    of satisfied requirements. A PASS is observe-only — it is evidence for the
    human approval flow, never authorization itself."""
    cid = _correlation_id(body.correlationId)
    cfg = _config(cid)
    verdict = cfg.evaluate_release_gate(
        satisfied=body.satisfied, correlation_id=cid
    )
    response = {
        "success": True,
        "verdict": verdict.as_dict(),
        "correlationId": cid,
    }
    return _signed(response)
