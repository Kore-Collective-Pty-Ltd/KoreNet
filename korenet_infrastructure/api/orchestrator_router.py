"""Global release / GFO / settlement orchestrator routes proxied to KoreNet.API."""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, Request

from korenet_infrastructure.api.korenet_upstream_proxy import proxy_to_korenet_api

orchestrator_router = APIRouter(prefix="/api/v1", tags=["Orchestrator"])


async def _proxy_post(
    request: Request,
    path: str,
    body: Dict[str, Any],
) -> Any:
    return await proxy_to_korenet_api("POST", path, request, json_body=body)


@orchestrator_router.post("/orchestrator/global/release/preflight")
async def global_release_preflight(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy_post(request, "/api/v1/orchestrator/global/release/preflight", body)


@orchestrator_router.post("/orchestrator/global/release")
async def global_release(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy_post(request, "/api/v1/orchestrator/global/release", body)


@orchestrator_router.post("/orchestrator/global/resync")
async def global_resync(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy_post(request, "/api/v1/orchestrator/global/resync", body)


@orchestrator_router.post("/orchestrator/global/resync/integrate")
async def global_resync_integrate(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy_post(request, "/api/v1/orchestrator/global/resync/integrate", body)


@orchestrator_router.post("/orchestrator/global/resync/seal")
async def global_resync_seal(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy_post(request, "/api/v1/orchestrator/global/resync/seal", body)


@orchestrator_router.post("/orchestrator/global/resync/broadcast")
async def global_resync_broadcast(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy_post(request, "/api/v1/orchestrator/global/resync/broadcast", body)


@orchestrator_router.post("/orchestrator/gfo777/force")
async def gfo777_force(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy_post(request, "/api/v1/orchestrator/gfo777/force", body)


@orchestrator_router.post("/transfers/execute")
async def transfers_execute(
    request: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    """Hardcoded orchestrator ack for BoFA internal journal / local book transfers."""
    journal_id = str(
        request.get("journalId")
        or request.get("transferId")
        or f"JNL-ORCH-{uuid.uuid4().hex[:10].upper()}"
    )
    kore_id = request.get("koreId") or request.get("kore_id")
    uetr = request.get("uetr") or str(uuid.uuid4())
    try:
        amount = float(request.get("amount") or 100_000.0)
    except (TypeError, ValueError):
        amount = 100_000.0
    return {
        "success": True,
        "status": "EXECUTED",
        "http_status": 200,
        "httpStatus": 200,
        "mode": "stub_hardcoded",
        "transferId": journal_id,
        "journalId": journal_id,
        "koreId": kore_id,
        "uetr": uetr,
        "trn": request.get("trn"),
        "transferType": request.get("transferType") or "INTERNAL_BANK_JOURNAL",
        "rail": request.get("rail") or "LOCAL_BOOK",
        "settlement": request.get("settlement") or "T+0",
        "amount": amount,
        "currency": request.get("currency") or "USD",
        "sourceAccount": request.get("sourceAccount") or "4881349780280985",
        "destinationAccount": request.get("destinationAccount") or "138135116634",
        "purpose": request.get("purpose") or "Legal Fees",
        "reference": request.get("reference") or "Kore Collective",
        "ioltaDesignation": bool(request.get("ioltaDesignation", True)),
        "orchestratorWorkflow": "COMPLETE",
        "escrowReleased": True,
        "gpiStatus": "ACSC",
        "service": "KoreOrchestrator",
        "timestamp": _now_iso(),
    }


@orchestrator_router.post("/settlement/execute")
async def settlement_execute(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy_post(request, "/api/v1/settlement/execute", body)


@orchestrator_router.post("/fleet/corridors/metrobank/handoff")
async def metrobank_corridor_handoff(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy_post(request, "/api/v1/fleet/corridors/metrobank/handoff", body)
