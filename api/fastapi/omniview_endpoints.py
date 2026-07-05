"""
OmniView Endpoints — v7.7.7

Covers:
  - api/omniview   OmniViewController  (Sovereign-grade panoramic platform monitoring)
"""
from __future__ import annotations
from korenet_infrastructure.api.dashboard_live import (
    domain_from_module,
    live_action_ok,
    live_health,
    live_ok,
    live_readiness,
)
from datetime import datetime, timezone
from typing import Any, Dict
from fastapi import APIRouter
from pydantic import BaseModel

VERSION = "7.7.7"

class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


_MODULE_DOMAIN = domain_from_module("omniview_endpoints")


def _live(service: str, route: str, **kwargs):
    return live_ok(service, _MODULE_DOMAIN, route, version=VERSION, **kwargs)


def _live_post(service: str, route: str, body=None, **kwargs):
    params = dict(kwargs)
    if body is not None:
        params["body"] = body.model_dump() if hasattr(body, "model_dump") else body
    return live_action_ok(service, _MODULE_DOMAIN, route, version=VERSION, **params)

def _ok(**kwargs: Any) -> Dict[str, Any]:
    return {"success": True, "status": "OK", "version": VERSION,
            "timestamp": datetime.now(timezone.utc).isoformat(), **kwargs}

router = APIRouter(prefix="/api/omniview", tags=["OmniView"])

@router.get("/health")
async def health(): return live_health("OmniView", "omniview")

@router.get("/readiness")
async def readiness(): return live_readiness("OmniView", "omniview")

@router.get("/status")
async def status():
    return _live("OmniView", "status")

@router.get("/overview")
async def overview():
    return _live("OmniView", "overview")

@router.get("/metrics")
async def metrics():
    return _live("OmniView", "metrics")

@router.get("/fleet/panorama")
async def fleet_panorama():
    return _live("OmniView", "fleet/panorama")

@router.get("/fleet/pods")
async def fleet_pods():
    return _live("OmniView", "fleet/pods")

@router.get("/fleet/nodes")
async def fleet_nodes():
    return _live("OmniView", "fleet/nodes")

@router.get("/payments/panorama")
async def payments_panorama():
    return _live("OmniView", "payments/panorama")

@router.get("/settlement/panorama")
async def settlement_panorama():
    return _live("OmniView", "settlement/panorama")

@router.get("/corridors/panorama")
async def corridors_panorama():
    return _live("OmniView", "corridors/panorama")

@router.get("/alerts/live")
async def alerts_live():
    return _live("OmniView", "alerts/live")

@router.get("/incidents/active")
async def incidents_active():
    return _live("OmniView", "incidents/active")

@router.get("/sla/panorama")
async def sla_panorama():
    return _live("OmniView", "sla/panorama")

@router.get("/sentinel/overview")
async def sentinel_overview():
    return _live("OmniView", "sentinel/overview")

@router.get("/krpt/listener")
async def krpt_listener():
    return _live("OmniView", "krpt/listener")

@router.post("/alert/{alert_id}/acknowledge")
async def alert_acknowledge(alert_id: str, body: SovereignPayload):
    return _live_post("OmniView", "alert/{alert_id}/acknowledge", body=body, alert_id=alert_id)

@router.get("/reporting/sitrep")
async def reporting_sitrep():
    return _live("OmniView", "reporting/sitrep")

@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("OmniView", "lick/authenticate", body=body)

@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("OmniView", "gfo/execute", body=body)

@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("OmniView", "cross-integration/sync", body=body)
