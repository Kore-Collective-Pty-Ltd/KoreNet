"""Treasury Dashboard Endpoints — v7.7.7"""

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


_MODULE_DOMAIN = domain_from_module("treasury_dashboard_endpoints")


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

router = APIRouter(prefix="/api/treasury-dashboard", tags=["Treasury Dashboard"])


@router.get("/health")
async def health():
    return live_health("TreasuryDashboard", "treasury-dashboard")


@router.get("/readiness")
async def readiness():
    return live_readiness("TreasuryDashboard", "treasury-dashboard")


@router.get("/status")
async def status():
    return _live("TreasuryDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("TreasuryDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("TreasuryDashboard", "metrics")


@router.get("/positions")
async def positions():
    return _live("TreasuryDashboard", "positions")


@router.get("/positions/{asset_id}")
async def position_detail(asset_id: str):
    return _live("TreasuryDashboard", "positions/{asset_id}", asset_id=asset_id)


@router.get("/reserves")
async def reserves():
    return _live("TreasuryDashboard", "reserves")


@router.get("/reserves/{currency}")
async def reserve_by_currency(currency: str):
    return _live("TreasuryDashboard", "reserves/{currency}", currency=currency)


@router.get("/bonds")
async def bonds():
    return _live("TreasuryDashboard", "bonds")


@router.get("/bonds/{isin}")
async def bond_detail(isin: str):
    return _live("TreasuryDashboard", "bonds/{isin}", isin=isin)


@router.get("/fx/exposure")
async def fx_exposure():
    return _live("TreasuryDashboard", "fx/exposure")


@router.get("/liquidity/status")
async def liquidity_status():
    return _live("TreasuryDashboard", "liquidity/status")


@router.get("/assert/status")
async def assert_status():
    return _live("TreasuryDashboard", "assert/status")


@router.get("/reporting/daily")
async def reporting_daily():
    return _live("TreasuryDashboard", "reporting/daily")


@router.post("/position/rebalance")
async def position_rebalance(body: SovereignPayload):
    return _live_post("TreasuryDashboard", "position/rebalance", body=body)


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("TreasuryDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("TreasuryDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("TreasuryDashboard", "cross-integration/sync", body=body)
