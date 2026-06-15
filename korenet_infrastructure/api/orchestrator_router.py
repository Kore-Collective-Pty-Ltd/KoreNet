"""Global release / GFO / settlement orchestrator routes proxied to KoreNet.API."""
from __future__ import annotations

from typing import Any, Dict

<<<<<<< HEAD
from fastapi import APIRouter, Body, Request

from korenet_infrastructure.api.korenet_upstream_proxy import proxy_to_korenet_api
=======
from fastapi import APIRouter, Body, Depends, Request

from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher
from korenet_infrastructure.services.bofa_treasury_journal_service import (
    BofaTreasuryJournalService,
)
>>>>>>> origin/main

orchestrator_router = APIRouter(prefix="/api/v1", tags=["Orchestrator"])


<<<<<<< HEAD
async def _proxy_post(
    request: Request,
    path: str,
    body: Dict[str, Any],
) -> Any:
    return await proxy_to_korenet_api("POST", path, request, json_body=body)
=======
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
>>>>>>> origin/main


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
    service: BofaTreasuryJournalService = Depends(_orchestrator_journal_service),
) -> Dict[str, Any]:
    return service.execute_orchestrated_transfer(request)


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
