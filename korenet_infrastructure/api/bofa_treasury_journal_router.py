<<<<<<< HEAD
"""BoFA treasury journal entry API routes (real implementation - no stubs)."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Request

from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher
from korenet_infrastructure.services.bofa_treasury_journal_service import (
    BofaTreasuryJournalService,
)

v1_treasury_router = APIRouter(prefix="/api/v1/treasury", tags=["BoFA Treasury Journal"])
treasury_log_router = APIRouter(prefix="/api/treasury", tags=["Treasury Journal Log"])
v1_bofa_router = APIRouter(prefix="/api/v1", tags=["BoFA Bank Connector"])


def _rail_dispatcher(request: Request) -> Optional[RailDispatcher]:
    return getattr(request.app.state, "rail_dispatcher", None)


def _service(
    rail_dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> BofaTreasuryJournalService:
    return BofaTreasuryJournalService(rail_dispatcher=rail_dispatcher)


@v1_treasury_router.post("/journal-entry")
async def treasury_journal_entry(
    body: Dict[str, Any] = Body(default_factory=dict),
    service: BofaTreasuryJournalService = Depends(_service),
) -> Dict[str, Any]:
    return service.execute_journal_entry(body)


@treasury_log_router.post("/journal/log")
async def treasury_journal_log(
    body: Dict[str, Any] = Body(default_factory=dict),
    service: BofaTreasuryJournalService = Depends(_service),
) -> Dict[str, Any]:
    return service.log_journal_entry(body)


@treasury_log_router.post("/journal/entry")
async def treasury_journal_entry_alias(
    body: Dict[str, Any] = Body(default_factory=dict),
    service: BofaTreasuryJournalService = Depends(_service),
) -> Dict[str, Any]:
    return service.execute_journal_entry(body)


@v1_bofa_router.post("/bofa/journal-entry")
async def bofa_connector_journal_entry(
    body: Dict[str, Any] = Body(default_factory=dict),
    service: BofaTreasuryJournalService = Depends(_service),
) -> Dict[str, Any]:
    result = service.execute_journal_entry(body)
    result["connector"] = "BOFA"
    result["connectorStatus"] = "ACKNOWLEDGED"
    return result


@v1_bofa_router.post("/transfers/execute")
async def orchestrator_transfers_execute(
    body: Dict[str, Any] = Body(default_factory=dict),
    service: BofaTreasuryJournalService = Depends(_service),
) -> Dict[str, Any]:
    return service.execute_orchestrated_transfer(body)


@v1_bofa_router.get("/bofa/journal-entry/health")
async def bofa_connector_health(request: Request) -> Dict[str, Any]:
    dispatcher = getattr(request.app.state, "rail_dispatcher", None)
    ready = bool(dispatcher and dispatcher.is_initialized)
    return {
        "ready": ready,
        "connector": "BOFA",
        "mode": "api_2xx" if ready else "api_failclosed",
    }


router = APIRouter()
router.include_router(v1_treasury_router)
router.include_router(treasury_log_router)
router.include_router(v1_bofa_router)
=======
"""BoFA treasury journal entry API routes (real implementation — no stubs)."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Request

from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher
from korenet_infrastructure.services.bofa_treasury_journal_service import (
    BofaTreasuryJournalService,
)

v1_treasury_router = APIRouter(prefix="/api/v1/treasury", tags=["BoFA Treasury Journal"])
treasury_log_router = APIRouter(prefix="/api/treasury", tags=["Treasury Journal Log"])
v1_bofa_router = APIRouter(prefix="/api/v1", tags=["BoFA Bank Connector"])


def _rail_dispatcher(request: Request) -> Optional[RailDispatcher]:
    return getattr(request.app.state, "rail_dispatcher", None)


def _service(
    rail_dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> BofaTreasuryJournalService:
    return BofaTreasuryJournalService(rail_dispatcher=rail_dispatcher)


@v1_treasury_router.post("/journal-entry")
async def treasury_journal_entry(
    body: Dict[str, Any] = Body(default_factory=dict),
    service: BofaTreasuryJournalService = Depends(_service),
) -> Dict[str, Any]:
    return service.execute_journal_entry(body)


@treasury_log_router.post("/journal/log")
async def treasury_journal_log(
    body: Dict[str, Any] = Body(default_factory=dict),
    service: BofaTreasuryJournalService = Depends(_service),
) -> Dict[str, Any]:
    return service.log_journal_entry(body)


@v1_bofa_router.post("/bofa/journal-entry")
async def bofa_connector_journal_entry(
    body: Dict[str, Any] = Body(default_factory=dict),
    service: BofaTreasuryJournalService = Depends(_service),
) -> Dict[str, Any]:
    result = service.execute_journal_entry(body)
    result["connector"] = "BOFA"
    result["connectorStatus"] = "ACKNOWLEDGED"
    return result


@v1_bofa_router.post("/transfers/execute")
async def orchestrator_transfers_execute(
    body: Dict[str, Any] = Body(default_factory=dict),
    service: BofaTreasuryJournalService = Depends(_service),
) -> Dict[str, Any]:
    return service.execute_orchestrated_transfer(body)


@v1_bofa_router.get("/bofa/journal-entry/health")
async def bofa_connector_health(request: Request) -> Dict[str, Any]:
    dispatcher = getattr(request.app.state, "rail_dispatcher", None)
    ready = bool(dispatcher and dispatcher.is_initialized)
    return {
        "ready": ready,
        "connector": "BOFA",
        "mode": "api_2xx" if ready else "api_failclosed",
    }


router = APIRouter()
router.include_router(v1_treasury_router)
router.include_router(treasury_log_router)
router.include_router(v1_bofa_router)
>>>>>>> origin/main
