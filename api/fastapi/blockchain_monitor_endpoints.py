"""Blockchain Monitor Dashboard Endpoints — v7.7.7"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

VERSION = "7.7.7"


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


def _ok(**kwargs: Any) -> Dict[str, Any]:
    return {
        "success": True,
        "status": "OK",
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **kwargs,
    }


def _backend_required(operation: str):
    """Fail-closed: no live chain-monitor / indexer / RPC backend is wired, so
    the dashboard refuses to fabricate a successful state change or auth. These
    operations return 503 until a real backend is connected - no simulated
    success, no local fallback."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "blockchain_monitor_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live blockchain monitor / indexer "
                "backend. This endpoint will not fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/blockchain-monitor", tags=["Blockchain Monitor"])


@router.get("/health")
async def health():
    return _ok(service="BlockchainMonitor", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "BlockchainMonitor"}


@router.get("/status")
async def status():
    return _ok(
        service="BlockchainMonitor",
        monitorState="LIVE",
        chainsMonitored=0,
        blocksProcessedToday=0,
        alertsOpen=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="BlockchainMonitor",
        chainsActive=0,
        totalBlocks=0,
        pendingTx=0,
        confirmedTx24h=0,
        anomaliesDetected=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="BlockchainMonitor",
        blocksPerHour=0,
        avgConfirmationSec=0,
        reorgDepth=0,
        mempoolSize=0,
    )


@router.get("/chains")
async def chains():
    return _ok(service="BlockchainMonitor", chains=[], total=0, synced=0, lagging=0)


@router.get("/chains/{chain_id}")
async def chain_detail(chain_id: str):
    # No RPC tip source is wired: report UNKNOWN rather than asserting SYNCED at
    # height 0 (no fabricated chain health).
    return _ok(
        service="BlockchainMonitor",
        chainId=chain_id,
        state="UNKNOWN",
        blockHeight=0,
        lastBlockAt=None,
        tps=0,
    )


@router.get("/chains/{chain_id}/blocks")
async def chain_blocks(chain_id: str):
    return _ok(service="BlockchainMonitor", chainId=chain_id, blocks=[], latest=0)


@router.get("/transactions/pending")
async def transactions_pending():
    return _ok(service="BlockchainMonitor", pending=[], total=0, oldestAgeSec=0)


@router.get("/transactions/{tx_hash}")
async def transaction_detail(tx_hash: str):
    return _ok(
        service="BlockchainMonitor",
        txHash=tx_hash,
        status=None,
        confirmations=0,
        blockHeight=None,
    )


@router.get("/alerts")
async def alerts():
    return _ok(
        service="BlockchainMonitor",
        alerts=[],
        total=0,
        critical=0,
        reorgs=0,
        doubleSpends=0,
    )


@router.get("/nodes/status")
async def nodes_status():
    # No node inventory is wired: with zero known nodes we cannot assert
    # all-synced (that would be a fabricated health claim).
    return _ok(
        service="BlockchainMonitor",
        btcNodes=0,
        ethNodes=0,
        koreNodes=0,
        allSynced=False,
    )


@router.get("/bridges/status")
async def bridges_status():
    return _ok(service="BlockchainMonitor", bridges=[], active=0, tvlUSD=0, pending=0)


@router.get("/smart-contracts/monitor")
async def smart_contracts_monitor():
    return _ok(
        service="BlockchainMonitor", contractsWatched=0, eventsToday=0, anomalies=0
    )


@router.post("/alert/{alert_id}/acknowledge")
async def alert_acknowledge(alert_id: str, body: SovereignPayload):
    _backend_required(f"alert.acknowledge:{alert_id}")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "BlockchainMonitor", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("BlockchainMonitor", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "BlockchainMonitor", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
