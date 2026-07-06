"""
CRM Portal Endpoints — v7.7.7

Covers:
  - api/crm   CRMController
"""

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
    """Fail-closed: no live CRM backend is wired (this is the FastAPI compat
    stub, not the real services/crm-portal login), so state-changing CRM
    operations refuse to fabricate success and return 503. Literal 503 is used
    because the status() route below shadows the imported fastapi.status."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "crm_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live CRM backend. This endpoint will "
                "not fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/crm", tags=["CRM Portal"])


@router.get("/health")
async def health():
    return _ok(service="CRM", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "CRM"}


@router.get("/status")
async def status():
    return _ok(
        service="CRM", clientsActive=0, leadsOpen=0, casesOpen=0, crmState="UNKNOWN"
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="CRM",
        totalClients=0,
        totalLeads=0,
        conversionRate=0.0,
        revenueThisMonth=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="CRM",
        newClientsToday=0,
        churnRate=0.0,
        nps=0,
        avgTicketResolutionHours=0,
    )


@router.get("/clients")
async def clients():
    return _ok(service="CRM", clients=[], total=0, active=0, suspended=0)


@router.get("/clients/{client_id}")
async def client_detail(client_id: str):
    return _ok(
        service="CRM",
        clientId=client_id,
        status="UNKNOWN",
        tier="STANDARD",
        kycState="UNVERIFIED",
    )


@router.post("/clients/create")
async def client_create(body: SovereignPayload):
    sqga_audit("CrmPortal", "client.create", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("client.create")


@router.post("/clients/{client_id}/update")
async def client_update(client_id: str, body: SovereignPayload):
    _backend_required(f"client.update:{client_id}")


@router.post("/clients/{client_id}/suspend")
async def client_suspend(client_id: str, body: SovereignPayload):
    _backend_required(f"client.suspend:{client_id}")


@router.get("/leads")
async def leads():
    return _ok(service="CRM", leads=[], total=0, hot=0, warm=0, cold=0)


@router.post("/leads/create")
async def lead_create(body: SovereignPayload):
    sqga_audit("CrmPortal", "lead.create", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lead.create")


@router.post("/leads/{lead_id}/convert")
async def lead_convert(lead_id: str, body: SovereignPayload):
    _backend_required(f"lead.convert:{lead_id}")


@router.get("/cases")
async def cases():
    return _ok(service="CRM", cases=[], open=0, resolved=0, escalated=0)


@router.get("/cases/{case_id}")
async def case_detail(case_id: str):
    return _ok(
        service="CRM", caseId=case_id, status="OPEN", priority="MEDIUM", assignedTo=None
    )


@router.post("/cases/create")
async def case_create(body: SovereignPayload):
    sqga_audit("CrmPortal", "case.create", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("case.create")


@router.post("/cases/{case_id}/resolve")
async def case_resolve(case_id: str, body: SovereignPayload):
    _backend_required(f"case.resolve:{case_id}")


@router.get("/instruments")
async def instruments():
    return _ok(service="CRM", instruments=[], total=0, activeProducts=0)


@router.get("/kyc/status")
async def kyc_status():
    return _ok(service="CRM", pendingKyc=0, verifiedToday=0, failedToday=0)


@router.get("/notifications")
async def notifications():
    return _ok(service="CRM", notifications=[], unread=0, total=0)


@router.get("/reporting/summary")
async def reporting_summary():
    return _ok(
        service="CRM",
        period="monthly",
        newClients=0,
        closedLeads=0,
        resolvedCases=0,
        revenueUSD=0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("CrmPortal", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("CrmPortal", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit("CrmPortal", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("cross-integration.sync")
