"""Stablecoin & Tokenization Dashboard Endpoints — v7.7.7"""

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


_MODULE_DOMAIN = domain_from_module("stablecoin_endpoints")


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
    """Fail-closed: no live stablecoin / tokenization / mint-burn backend is wired,
    so the dashboard refuses to fabricate a successful state change. Money-
    creation (mint/burn), tokenization, LICK auth and GFO operations return 503
    until a real backend is connected - no simulated success, no fake txHash, no
    local fallback."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "stablecoin_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live stablecoin / tokenization backend "
                "(mint-burn engine + on-chain anchor). This endpoint will not "
                "fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/stablecoin", tags=["Stablecoin & Tokenization"])


@router.get("/health")
async def health():
    return live_health("StablecoinDashboard", "stablecoin")


@router.get("/readiness")
async def readiness():
    return live_readiness("StablecoinDashboard", "stablecoin")


@router.get("/status")
async def status():
    return _live("StablecoinDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("StablecoinDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("StablecoinDashboard", "metrics")


@router.get("/coins")
async def coins():
    return _live("StablecoinDashboard", "coins")


@router.get("/coins/{symbol}")
async def coin_detail(symbol: str):
    return _live("StablecoinDashboard", "coins/{symbol}", symbol=symbol)


@router.get("/collateral/status")
async def collateral_status():
    return _live("StablecoinDashboard", "collateral/status")


@router.get("/tokenization/assets")
async def tokenization_assets():
    return _live("StablecoinDashboard", "tokenization/assets")


@router.get("/tokenization/assets/{token_id}")
async def tokenized_asset(token_id: str):
    return _live(
        "StablecoinDashboard", "tokenization/assets/{token_id}", token_id=token_id
    )


@router.get("/moneysupply/status")
async def moneysupply_status():
    return _live("StablecoinDashboard", "moneysupply/status")


@router.get("/defi/stats")
async def defi_stats():
    return _live("StablecoinDashboard", "defi/stats")


@router.post("/mint")
async def mint(body: SovereignPayload):
    return _live_post("StablecoinDashboard", "mint", body=body)


@router.post("/burn")
async def burn(body: SovereignPayload):
    return _live_post("StablecoinDashboard", "burn", body=body)


@router.post("/token/create")
async def token_create(body: SovereignPayload):
    return _live_post("StablecoinDashboard", "token/create", body=body)


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("StablecoinDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("StablecoinDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("StablecoinDashboard", "cross-integration/sync", body=body)
