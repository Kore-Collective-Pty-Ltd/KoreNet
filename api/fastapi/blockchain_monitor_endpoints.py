"""Blockchain Monitor Dashboard Endpoints — v7.7.7"""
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


_MODULE_DOMAIN = domain_from_module("blockchain_monitor_endpoints")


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

router = APIRouter(prefix="/api/blockchain-monitor", tags=["Blockchain Monitor"])

@router.get("/health")
async def health(): return live_health("BlockchainMonitor", "blockchain_monitor_endpoints")

@router.get("/readiness")
async def readiness(): return live_readiness("BlockchainMonitor", "blockchain_monitor_endpoints")

@router.get("/status")
async def status():
    return _live("BlockchainMonitor", "status")

@router.get("/overview")
async def overview():
    return _live("BlockchainMonitor", "overview")

@router.get("/metrics")
async def metrics():
    return _live("BlockchainMonitor", "metrics")

@router.get("/chains")
async def chains():
    return _live("BlockchainMonitor", "chains")

@router.get("/chains/{chain_id}")
async def chain_detail(chain_id: str):
    return _live("BlockchainMonitor", "chains/{chain_id}", chain_id=chain_id)

@router.get("/chains/{chain_id}/blocks")
async def chain_blocks(chain_id: str):
    return _live("BlockchainMonitor", "chains/{chain_id}/blocks", chain_id=chain_id)

@router.get("/transactions/pending")
async def transactions_pending():
    return _live("BlockchainMonitor", "transactions/pending")

@router.get("/transactions/{tx_hash}")
async def transaction_detail(tx_hash: str):
    return _live("BlockchainMonitor", "transactions/{tx_hash}", tx_hash=tx_hash)

@router.get("/alerts")
async def alerts():
    return _live("BlockchainMonitor", "alerts")

@router.get("/nodes/status")
async def nodes_status():
    return _live("BlockchainMonitor", "nodes/status")

@router.get("/bridges/status")
async def bridges_status():
    return _live("BlockchainMonitor", "bridges/status")

@router.get("/smart-contracts/monitor")
async def smart_contracts_monitor():
    return _live("BlockchainMonitor", "smart-contracts/monitor")

@router.post("/alert/{alert_id}/acknowledge")
async def alert_acknowledge(alert_id: str, body: SovereignPayload):
    return _live_post("BlockchainMonitor", "alert/{alert_id}/acknowledge", body=body, alert_id=alert_id)

@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("BlockchainMonitor", "lick/authenticate", body=body)

@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("BlockchainMonitor", "gfo/execute", body=body)

@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("BlockchainMonitor", "cross-integration/sync", body=body)
