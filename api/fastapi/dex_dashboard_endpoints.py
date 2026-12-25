"""
DEX Dashboard Endpoints — v7.7.7

Covers:
  - api/dex   DEXController  (Decentralised Exchange)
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


_MODULE_DOMAIN = domain_from_module("dex_dashboard_endpoints")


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

router = APIRouter(prefix="/api/dex", tags=["DEX Dashboard"])


@router.get("/health")
async def health():
    return live_health("DEX", "dex_dashboard_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("DEX", "dex_dashboard_endpoints")


@router.get("/status")
async def status():
    return _live("DEX", "status")


@router.get("/overview")
async def overview():
    return _live("DEX", "overview")


@router.get("/metrics")
async def metrics():
    return _live("DEX", "metrics")


@router.get("/pools")
async def pools():
    return _live("DEX", "pools")


@router.get("/pools/{pool_id}")
async def pool_detail(pool_id: str):
    return _live("DEX", "pools/{pool_id}", pool_id=pool_id)


@router.post("/pool/create")
async def pool_create(body: SovereignPayload):
    return _live_post("DEX", "pool/create", body=body)


@router.post("/swap/execute")
async def swap_execute(body: SovereignPayload):
    return _live_post("DEX", "swap/execute", body=body)


@router.get("/swap/quote")
async def swap_quote():
    return _live("DEX", "swap/quote")


@router.post("/liquidity/add")
async def liquidity_add(body: SovereignPayload):
    return _live_post("DEX", "liquidity/add", body=body)


@router.post("/liquidity/remove")
async def liquidity_remove(body: SovereignPayload):
    return _live_post("DEX", "liquidity/remove", body=body)


@router.get("/tokens")
async def tokens():
    return _live("DEX", "tokens")


@router.get("/tokens/{symbol}/price")
async def token_price(symbol: str):
    return _live("DEX", "tokens/{symbol}/price", symbol=symbol)


@router.get("/atomic-swap/status")
async def atomic_swap_status():
    return _live("DEX", "atomic-swap/status")


@router.post("/atomic-swap/initiate")
async def atomic_swap_initiate(body: SovereignPayload):
    return _live_post("DEX", "atomic-swap/initiate", body=body)


@router.get("/flash-loan/stats")
async def flash_loan_stats():
    return _live("DEX", "flash-loan/stats")


@router.get("/reporting/summary")
async def reporting_summary():
    return _live("DEX", "reporting/summary")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("DEX", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("DEX", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("DEX", "cross-integration/sync", body=body)
