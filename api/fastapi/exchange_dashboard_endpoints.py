"""
Exchange Dashboard Endpoints — v7.7.7

Covers:
  - api/exchange-dashboard   ExchangeDashboardController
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


_MODULE_DOMAIN = domain_from_module("exchange_dashboard_endpoints")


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

router = APIRouter(prefix="/api/exchange-dashboard", tags=["Exchange Dashboard"])


@router.get("/health")
async def health():
    return live_health("ExchangeDashboard", "exchange_dashboard_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("ExchangeDashboard", "exchange_dashboard_endpoints")


@router.get("/status")
async def status():
    return _live("ExchangeDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("ExchangeDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("ExchangeDashboard", "metrics")


@router.get("/orderbook/{pair}")
async def orderbook(pair: str):
    return _live("ExchangeDashboard", "orderbook/{pair}", pair=pair)


@router.get("/trades/recent")
async def trades_recent():
    return _live("ExchangeDashboard", "trades/recent")


@router.get("/pairs")
async def pairs():
    return _live("ExchangeDashboard", "pairs")


@router.get("/pairs/{pair}/summary")
async def pair_summary(pair: str):
    return _live("ExchangeDashboard", "pairs/{pair}/summary", pair=pair)


@router.get("/liquidity")
async def liquidity():
    return _live("ExchangeDashboard", "liquidity")


@router.get("/dex/stats")
async def dex_stats():
    return _live("ExchangeDashboard", "dex/stats")


@router.get("/fees/summary")
async def fees_summary():
    return _live("ExchangeDashboard", "fees/summary")


@router.post("/order/place")
async def order_place(body: SovereignPayload):
    return _live_post("ExchangeDashboard", "order/place", body=body)


@router.post("/order/{order_id}/cancel")
async def order_cancel(order_id: str, body: SovereignPayload):
    return _live_post(
        "ExchangeDashboard", "order/{order_id}/cancel", body=body, order_id=order_id
    )


@router.get("/reporting/summary")
async def reporting_summary():
    return _live("ExchangeDashboard", "reporting/summary")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("ExchangeDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("ExchangeDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("ExchangeDashboard", "cross-integration/sync", body=body)
