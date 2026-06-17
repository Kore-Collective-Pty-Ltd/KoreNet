"""Atomic Settlement Dashboard Endpoints — v7.7.7"""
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


_MODULE_DOMAIN = domain_from_module("atomic_settlement_endpoints")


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

router = APIRouter(prefix="/api/atomic-settlement", tags=["Atomic Settlement"])

@router.get("/health")
async def health(): return live_health("AtomicSettlement", "atomic_settlement_endpoints")

@router.get("/readiness")
async def readiness(): return live_readiness("AtomicSettlement", "atomic_settlement_endpoints")

@router.get("/status")
async def status():
    return _live("AtomicSettlement", "status")

@router.get("/overview")
async def overview():
    return _live("AtomicSettlement", "overview")

@router.get("/metrics")
async def metrics():
    return _live("AtomicSettlement", "metrics")

@router.get("/swaps/active")
async def swaps_active():
    return _live("AtomicSettlement", "swaps/active")

@router.get("/swaps/{swap_id}")
async def swap_detail(swap_id: str):
    return _live("AtomicSettlement", "swaps/{swap_id}", swap_id=swap_id)

@router.get("/dvp/queue")
async def dvp_queue():
    return _live("AtomicSettlement", "dvp/queue")

@router.get("/dvp/{dvp_id}")
async def dvp_detail(dvp_id: str):
    return _live("AtomicSettlement", "dvp/{dvp_id}", dvp_id=dvp_id)

@router.get("/cross-chain/bridges")
async def cross_chain_bridges():
    return _live("AtomicSettlement", "cross-chain/bridges")

@router.get("/htlc/active")
async def htlc_active():
    return _live("AtomicSettlement", "htlc/active")

@router.get("/finality/status")
async def finality_status():
    return _live("AtomicSettlement", "finality/status")

@router.get("/corridors/atomic")
async def corridors_atomic():
    return _live("AtomicSettlement", "corridors/atomic")

@router.post("/swap/initiate")
async def swap_initiate(body: SovereignPayload):
    return _live_post("AtomicSettlement", "swap/initiate", body=body)

@router.post("/swap/{swap_id}/complete")
async def swap_complete(swap_id: str, body: SovereignPayload):
    return _live_post("AtomicSettlement", "swap/{swap_id}/complete", body=body, swap_id=swap_id)

@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("AtomicSettlement", "lick/authenticate", body=body)

@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("AtomicSettlement", "gfo/execute", body=body)

@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("AtomicSettlement", "cross-integration/sync", body=body)
