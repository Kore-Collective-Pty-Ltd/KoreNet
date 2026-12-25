"""OnekKore / One-KoreNet Dashboard Endpoints — v7.7.7"""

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


_MODULE_DOMAIN = domain_from_module("onekore_endpoints")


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
    """Fail-closed: no live One-KoreNet backend (network fabric + sovereign layer
    registry + GFO/LICK) is wired, so the unified dashboard refuses to fabricate a
    successful network connect, LICK auth or GFO execution. These return 503 until
    a real backend is connected - no simulated success."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "onekore_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live One-KoreNet backend. This endpoint "
                "will not fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/onekore", tags=["OneKore"])


@router.get("/health")
async def health():
    return live_health("OneKore", "onekore")


@router.get("/readiness")
async def readiness():
    return live_readiness("OneKore", "onekore")


@router.get("/status")
async def status():
    return _live("OneKore", "status")


@router.get("/overview")
async def overview():
    return _live("OneKore", "overview")


@router.get("/metrics")
async def metrics():
    return _live("OneKore", "metrics")


@router.get("/networks")
async def networks():
    return _live("OneKore", "networks")


@router.get("/networks/{network_id}")
async def network_detail(network_id: str):
    return _live("OneKore", "networks/{network_id}", network_id=network_id)


@router.get("/sovereign/layers")
async def sovereign_layers():
    return _live("OneKore", "sovereign/layers")


@router.get("/corridors/global")
async def corridors_global():
    return _live("OneKore", "corridors/global")


@router.get("/participants")
async def participants():
    return _live("OneKore", "participants")


@router.get("/one-dashboard/status")
async def one_dashboard_status():
    return _live("OneKore", "one-dashboard/status")


@router.get("/universal/bridges")
async def universal_bridges():
    return _live("OneKore", "universal/bridges")


@router.get("/omniversal/status")
async def omniversal_status():
    return _live("OneKore", "omniversal/status")


@router.get("/celestial/cqo")
async def celestial_cqo():
    return _live("OneKore", "celestial/cqo")


@router.get("/passport/omega")
async def passport_omega():
    return _live("OneKore", "passport/omega")


@router.post("/network/connect")
async def network_connect(body: SovereignPayload):
    return _live_post("OneKore", "network/connect", body=body)


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("OneKore", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("OneKore", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("OneKore", "cross-integration/sync", body=body)
