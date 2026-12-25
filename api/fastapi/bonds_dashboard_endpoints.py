"""Bonds Dashboard Endpoints — v7.7.7"""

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


_MODULE_DOMAIN = domain_from_module("bonds_dashboard_endpoints")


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

router = APIRouter(prefix="/api/bonds", tags=["Bonds Dashboard"])


@router.get("/health")
async def health():
    return live_health("BondsDashboard", "bonds_dashboard_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("BondsDashboard", "bonds_dashboard_endpoints")


@router.get("/status")
async def status():
    return _live("BondsDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("BondsDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("BondsDashboard", "metrics")


@router.get("/issuances")
async def issuances():
    return _live("BondsDashboard", "issuances")


@router.get("/issuances/{isin}")
async def issuance_detail(isin: str):
    return _live("BondsDashboard", "issuances/{isin}", isin=isin)


@router.get("/green")
async def green_bonds():
    return _live("BondsDashboard", "green")


@router.get("/acquisition")
async def acquisition_bonds():
    return _live("BondsDashboard", "acquisition")


@router.get("/sustainable-gold")
async def sustainable_gold():
    return _live("BondsDashboard", "sustainable-gold")


@router.get("/coupons/schedule")
async def coupons_schedule():
    return _live("BondsDashboard", "coupons/schedule")


@router.get("/certifications")
async def certifications():
    return _live("BondsDashboard", "certifications")


@router.get("/secondary-market")
async def secondary_market():
    return _live("BondsDashboard", "secondary-market")


@router.post("/issuance/create")
async def issuance_create(body: SovereignPayload):
    return _live_post("BondsDashboard", "issuance/create", body=body)


@router.post("/coupon/pay")
async def coupon_pay(body: SovereignPayload):
    return _live_post("BondsDashboard", "coupon/pay", body=body)


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("BondsDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("BondsDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("BondsDashboard", "cross-integration/sync", body=body)
