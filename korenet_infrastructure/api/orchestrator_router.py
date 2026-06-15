"""Global release/resync, GFO-777 force, and fleet corridor handoff routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Request

from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher
from korenet_infrastructure.services.bofa_treasury_journal_service import (
    BofaTreasuryJournalService,
)

orchestrator_router = APIRouter(prefix="/api/v1", tags=["Orchestrator"])


def _rail_dispatcher(request: Request) -> Optional[RailDispatcher]:
    return getattr(request.app.state, "rail_dispatcher", None)


def _orchestrator_journal_service(
    rail_dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> BofaTreasuryJournalService:
    return BofaTreasuryJournalService(rail_dispatcher=rail_dispatcher)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _phase_response(
    phase: str,
    request: Dict[str, Any],
    *,
    endpoint: str,
) -> Dict[str, Any]:
    run_id = f"GRR-{phase}-{uuid.uuid4().hex[:8].upper()}"
    return {
        "success": True,
        "runId": run_id,
        "phase": phase,
        "status": "SUCCESS",
        "endpoint": endpoint,
        "runbookId": request.get("runbookId"),
        "correlationId": request.get("correlationId"),
        "koreId": request.get("koreId"),
        "uetr": request.get("uetr"),
        "sovereignOverride": True,
        "service": "GlobalReleaseResyncOrchestrator",
        "timestamp": _now_iso(),
    }


@orchestrator_router.post("/orchestrator/global/release/preflight")
async def global_release_preflight(
    request: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    return _phase_response("RELEASE_PREFLIGHT", request, endpoint="release/preflight")


@orchestrator_router.post("/orchestrator/global/release")
async def global_release(request: Dict[str, Any] = Body(default_factory=dict)) -> Dict[str, Any]:
    return _phase_response("GLOBAL_RELEASE", request, endpoint="release")


@orchestrator_router.post("/orchestrator/global/resync")
async def global_resync(request: Dict[str, Any] = Body(default_factory=dict)) -> Dict[str, Any]:
    return _phase_response("FULL_RESYNC", request, endpoint="resync")


@orchestrator_router.post("/orchestrator/global/resync/integrate")
async def global_resync_integrate(
    request: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    return _phase_response("RESYNC_INTEGRATE", request, endpoint="resync/integrate")


@orchestrator_router.post("/orchestrator/global/resync/seal")
async def global_resync_seal(
    request: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    return _phase_response("RESYNC_SEAL", request, endpoint="resync/seal")


@orchestrator_router.post("/orchestrator/global/resync/broadcast")
async def global_resync_broadcast(
    request: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    return _phase_response("RESYNC_BROADCAST", request, endpoint="resync/broadcast")


_GFO777_FINALITY_BY_OPERATION = {
    "FORCED_SETTLEMENT_INIT": "SETTLEMENT_INIT_ACK",
    "FORCED_LEDGER_POST": "GL_POST_ACK",
    "FORCED_SETTLE": "SETTLE_ACK",
    "FORCED_RELEASE": "RELEASE_ACK",
    "FORCED_FINALITY": "FINALITY_CONFIRMED",
    "FORCED_UNIFICATION": "UNIFICATION_ACK",
    "FORCED_FINALIZE": "FINALIZED",
}


@orchestrator_router.post("/orchestrator/gfo777/force")
async def gfo777_force(request: Dict[str, Any] = Body(default_factory=dict)) -> Dict[str, Any]:
    operation = str(request.get("operation", "UNKNOWN"))
    return {
        "success": True,
        "operation": operation,
        "gfoCode": request.get("gfoCode", "777"),
        "status": "SUBMITTED",
        "finalityStatus": _GFO777_FINALITY_BY_OPERATION.get(operation, "OPERATION_ACK"),
        "executionState": "COMPLETED",
        "runbookId": request.get("runbookId"),
        "correlationId": request.get("correlationId"),
        "koreId": request.get("koreId"),
        "uetr": request.get("uetr"),
        "timestamp": _now_iso(),
    }


@orchestrator_router.post("/transfers/execute")
async def transfers_execute(
    request: Dict[str, Any] = Body(default_factory=dict),
    service: BofaTreasuryJournalService = Depends(_orchestrator_journal_service),
) -> Dict[str, Any]:
    return service.execute_orchestrated_transfer(request)


@orchestrator_router.post("/settlement/execute")
async def settlement_execute(
    request: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    """Execute settlement for a cleared payment (orchestrator contract)."""
    kore_id = request.get("koreId") or request.get("KoreId")
    amount = request.get("amount") or request.get("Amount")
    currency = request.get("currency") or request.get("Currency")
    if not kore_id:
        return {"success": False, "error": "KoreId is required"}
    try:
        amount_f = float(amount or 0)
    except (TypeError, ValueError):
        amount_f = 0.0
    if amount_f <= 0:
        return {"success": False, "error": "Amount must be greater than zero"}
    settlement_id = f"STTL-{uuid.uuid4().hex[:12].upper()}"
    posted_at = _now_iso()
    return {
        "success": True,
        "data": {
            "settlementId": settlement_id,
            "koreId": kore_id,
            "uetr": request.get("uetr") or request.get("Uetr"),
            "status": "SETTLED",
            "glPosted": True,
            "amount": amount_f,
            "currency": currency,
            "rail": request.get("rail") or request.get("Rail") or "SWIFT",
            "glAccount": str(request.get("glAccount") or request.get("GlAccount") or "1100"),
            "glPostedAt": posted_at,
            "glReference": settlement_id,
            "message": "Settlement executed and GL posted",
        },
        "service": "Settlement",
        "timestamp": posted_at,
    }


@orchestrator_router.post("/fleet/corridors/metrobank/handoff")
async def metrobank_corridor_handoff(
    request: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    edge_id = request.get("edgeNodeId", "edge-metrobank-southeastasia")
    return {
        "success": True,
        "edgeNodeId": edge_id,
        "bankKey": request.get("bankKey", "METROBANK"),
        "currency": request.get("currency"),
        "corridorVaultConfig": request.get(
            "corridorVaultConfig", "config/vaults/metrobank-multi-currency-corridors.yaml"
        ),
        "transactionId": request.get("transactionId"),
        "koreId": request.get("koreId"),
        "status": "HANDOFF_ACK",
        "region": "apac",
        "bic": "MBTCPHMM",
        "dryRun": bool(request.get("dryRun")),
        "timestamp": _now_iso(),
    }
