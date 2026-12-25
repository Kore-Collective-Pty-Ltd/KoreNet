"""FX / Forex Dashboard Endpoints — v7.7.7"""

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


_MODULE_DOMAIN = domain_from_module("forex_dashboard_endpoints")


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

router = APIRouter(prefix="/api/forex", tags=["FX Dashboard"])


@router.get("/health")
async def health():
    return live_health("ForexDashboard", "forex_dashboard_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("ForexDashboard", "forex_dashboard_endpoints")


@router.get("/status")
async def status():
    return _live("ForexDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("ForexDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("ForexDashboard", "metrics")


@router.get("/rates")
async def rates():
    return _live("ForexDashboard", "rates")


@router.get("/rates/{base}")
async def rates_by_base(base: str):
    return _live("ForexDashboard", "rates/{base}", base=base)


@router.get("/pairs")
async def pairs():
    return _live("ForexDashboard", "pairs")


@router.get("/pairs/{pair}")
async def pair_detail(pair: str):
    return _live("ForexDashboard", "pairs/{pair}", pair=pair)


@router.get("/pairs/{pair}/history")
async def pair_history(pair: str):
    return _live("ForexDashboard", "pairs/{pair}/history", pair=pair)


@router.get("/corridors")
async def corridors():
    return _live("ForexDashboard", "corridors")


@router.get("/corridors/{corridor_id}/rates")
async def corridor_rates(corridor_id: str):
    return _live(
        "ForexDashboard", "corridors/{corridor_id}/rates", corridor_id=corridor_id
    )


@router.get("/orders/open")
async def orders_open():
    return _live("ForexDashboard", "orders/open")


@router.get("/ndf/status")
async def ndf_status():
    return _live("ForexDashboard", "ndf/status")


@router.post("/order/execute")
async def order_execute(body: SovereignPayload):
    return _live_post("ForexDashboard", "order/execute", body=body)


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("ForexDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("ForexDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("ForexDashboard", "cross-integration/sync", body=body)
