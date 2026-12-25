"""
Africa Dashboard Endpoints — v7.7.7

Covers:
  - api/africa-dashboard   AfricaDashboardController
  (Pan-African sovereign payment intelligence)
"""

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


_MODULE_DOMAIN = domain_from_module("africa_dashboard_endpoints")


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

router = APIRouter(prefix="/api/africa-dashboard", tags=["Africa Dashboard"])


@router.get("/health")
async def health():
    return live_health("AfricaDashboard", "africa_dashboard_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("AfricaDashboard", "africa_dashboard_endpoints")


@router.get("/status")
async def status():
    return _live("AfricaDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("AfricaDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("AfricaDashboard", "metrics")


@router.get("/corridors")
async def corridors():
    return _live("AfricaDashboard", "corridors")


@router.get("/corridors/{corridor_id}")
async def corridor_detail(corridor_id: str):
    return _live("AfricaDashboard", "corridors/{corridor_id}", corridor_id=corridor_id)


@router.get("/countries")
async def countries():
    return _live("AfricaDashboard", "countries")


@router.get("/countries/{code}/status")
async def country_status(code: str):
    return _live("AfricaDashboard", "countries/{code}/status", code=code)


@router.get("/rails/status")
async def rails_status():
    return _live("AfricaDashboard", "rails/status")


@router.get("/sahara/status")
async def sahara_status():
    return _live("AfricaDashboard", "sahara/status")


@router.get("/commodity-nexus/status")
async def commodity_nexus_status():
    return _live("AfricaDashboard", "commodity-nexus/status")


@router.get("/aile/status")
async def aile_status():
    return _live("AfricaDashboard", "aile/status")


@router.get("/africa-token/status")
async def africa_token_status():
    return _live("AfricaDashboard", "africa-token/status")


@router.get("/reporting/regional")
async def reporting_regional():
    return _live("AfricaDashboard", "reporting/regional")


@router.post("/corridor/enable")
async def corridor_enable(body: SovereignPayload):
    return _live_post("AfricaDashboard", "corridor/enable", body=body)


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("AfricaDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("AfricaDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("AfricaDashboard", "cross-integration/sync", body=body)
