"""GBCC Dashboard Endpoints — v7.7.7"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from korenet_infrastructure.api.dashboard_live import (domain_from_module,
                                                       live_action_ok,
                                                       live_health, live_ok,
                                                       live_readiness)
from pydantic import BaseModel

VERSION = "7.7.7"


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


_MODULE_DOMAIN = domain_from_module("gbcc_dashboard_endpoints")


def _live(service: str, route: str, **kwargs):
    return live_ok(service, _MODULE_DOMAIN, route, version=VERSION, **kwargs)


def _live_post(service: str, route: str, body=None, **kwargs):
    params = dict(kwargs)
    if body is not None:
        params["body"] = body.model_dump() if hasattr(body, "model_dump") else body
    return live_action_ok(service, _MODULE_DOMAIN, route, version=VERSION, **params)


def _ok(**kwargs: Any) -> Dict[str, Any]:
    return {
        "success": True,
        "status": "OK",
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **kwargs,
    }


def _backend_required(operation: str):
    """Fail-closed: this dashboard has no wired backend, so it refuses to
    fabricate a successful state change. State-change POST operations return 503
    until a real backend is connected - no fabricated success, no local fallback."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "dashboard_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live backend. This endpoint will not "
                "fabricate success (fail-closed)."
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/gbcc-dashboard", tags=["GBCC Dashboard"])


@router.get("/health")
async def health():
    return live_health("GBCCDashboard", "gbcc_dashboard_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("GBCCDashboard", "gbcc_dashboard_endpoints")


@router.get("/status")
async def status():
    return _live("GBCCDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("GBCCDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("GBCCDashboard", "metrics")


@router.get("/transaction-flow")
async def transaction_flow():
    return _live("GBCCDashboard", "transaction-flow")


@router.get("/transaction-flow/{tx_ref}")
async def transaction_flow_detail(tx_ref: str):
    return _live("GBCCDashboard", "transaction-flow/{tx_ref}", tx_ref=tx_ref)


@router.get("/corridors")
async def corridors():
    return _live("GBCCDashboard", "corridors")


@router.get("/corridors/{corridor_id}/stats")
async def corridor_stats(corridor_id: str):
    return _live(
        "GBCCDashboard", "corridors/{corridor_id}/stats", corridor_id=corridor_id
    )


@router.get("/sentinel/events")
async def sentinel_events():
    return _live("GBCCDashboard", "sentinel/events")


@router.get("/sentinel/rules")
async def sentinel_rules():
    return _live("GBCCDashboard", "sentinel/rules")


@router.get("/aml/matrix")
async def aml_matrix():
    return _live("GBCCDashboard", "aml/matrix")


@router.get("/reporting/daily")
async def reporting_daily():
    return _live("GBCCDashboard", "reporting/daily")


@router.post("/rule/create")
async def rule_create(body: SovereignPayload):
    return _live_post("GBCCDashboard", "rule/create", body=body)


@router.post("/corridor/{corridor_id}/suspend")
async def corridor_suspend(corridor_id: str, body: SovereignPayload):
    return _live_post(
        "GBCCDashboard",
        "corridor/{corridor_id}/suspend",
        body=body,
        corridor_id=corridor_id,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("GBCCDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("GBCCDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("GBCCDashboard", "cross-integration/sync", body=body)
