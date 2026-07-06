"""
Bank Dashboard Endpoints — v7.7.7

Covers:
  - api/bank-dashboard   BankDashboardController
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

router = APIRouter(prefix="/api/bank-dashboard", tags=["Bank Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="BankDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "BankDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="BankDashboard",
        banksOnline=0,
        banksOffline=0,
        connectivityAlerts=0,
        onboardingPending=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="BankDashboard",
        totalBanks=0,
        activeBanks=0,
        correspondentBanks=0,
        countriesReached=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="BankDashboard",
        transactionsToday=0,
        valueProcessedUSD=0,
        avgSettlementTimeMs=0,
        failureRate=0.0,
    )


@router.get("/banks")
async def banks():
    return _ok(service="BankDashboard", banks=[], total=0, active=0, suspended=0)


@router.get("/banks/{bank_code}")
async def bank_detail(bank_code: str):
    return _ok(
        service="BankDashboard",
        bankCode=bank_code,
        status="ACTIVE",
        country=None,
        connectivityState="CONNECTED",
    )


@router.get("/correspondents")
async def correspondents():
    return _ok(service="BankDashboard", correspondents=[], total=0, activeRoutes=0)


@router.get("/onboarding/queue")
async def onboarding_queue():
    return _ok(
        service="BankDashboard", pending=[], total=0, approvedToday=0, rejectedToday=0
    )


@router.get("/connectivity/status")
async def connectivity_status():
    return _ok(
        service="BankDashboard",
        swiftConnected=False,
        rtgsConnected=False,
        isoConnected=False,
        apiConnected=False,
    )


@router.get("/nostro/coverage")
async def nostro_coverage():
    return _ok(
        service="BankDashboard",
        nostroAccounts=0,
        currenciesCovered=0,
        banksWithNostro=0,
    )


@router.get("/transactions/recent")
async def transactions_recent():
    return _ok(service="BankDashboard", transactions=[], count=0)


@router.post("/bank/onboard")
async def bank_onboard(body: SovereignPayload):
    sqga_audit("BankDashboard", "bank.onboard", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("bank.onboard")


@router.post("/bank/{bank_code}/suspend")
async def bank_suspend(bank_code: str, body: SovereignPayload):
    sqga_audit("BankDashboard", "bank.suspend", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("bank.suspend")


@router.post("/bank/{bank_code}/activate")
async def bank_activate(bank_code: str, body: SovereignPayload):
    sqga_audit("BankDashboard", "bank.activate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("bank.activate")


@router.get("/reporting/summary")
async def reporting_summary():
    return _ok(
        service="BankDashboard",
        date=datetime.now(timezone.utc).date().isoformat(),
        banksActive=0,
        transactionsProcessed=0,
        totalValueUSD=0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("BankDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("BankDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "BankDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
