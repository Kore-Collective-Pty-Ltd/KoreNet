"""
NCD Portal Endpoints — v7.7.7

Covers:
  - api/ncd   NCDController  (National Currency Deposit)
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
    """Fail-closed (MACHINE LAW): no live NCD (National Currency Deposit) backend
    - deposit/withdrawal engine, approval workflow, certification issuer,
    GFO/LICK - is wired, so the portal refuses to fabricate a successful deposit,
    withdrawal, withdrawal approval, certification, LICK auth or GFO execution.
    A fabricated money-movement approval is the single most dangerous fake on
    this surface. These return 503 until a real backend is connected."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "ncd_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live NCD backend (deposit/withdrawal +"
                " approval workflow). This endpoint will not fabricate success"
                " (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/ncd", tags=["NCD Portal"])


@router.get("/health")
async def health():
    return _ok(service="NCD", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "NCD"}


@router.get("/status")
async def status():
    return _ok(
        service="NCD",
        ncdState="UNKNOWN",
        depositsToday=0,
        withdrawalsToday=0,
        activeCurrencies=0,
        backendWired=False,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="NCD",
        totalDepositsUSD=0,
        totalWithdrawalsUSD=0,
        netPositionUSD=0,
        currenciesSupported=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="NCD",
        depositsPerDay=0,
        withdrawalsPerDay=0,
        avgProcessingMs=0,
        successRate=None,
        backendWired=False,
    )


@router.get("/currencies")
async def currencies():
    return _ok(service="NCD", currencies=[], totalSupported=0)


@router.get("/currencies/{currency}/balance")
async def currency_balance(currency: str):
    return _ok(
        service="NCD", currency=currency, totalDeposited=0, available=0, reserved=0
    )


@router.get("/deposits")
async def deposits():
    return _ok(service="NCD", deposits=[], total=0, pending=0, confirmed=0)


@router.get("/deposits/{ref}")
async def deposit_detail(ref: str):
    return _ok(
        service="NCD",
        ref=ref,
        found=False,
        status="UNKNOWN",
        currency=None,
        amount=0,
        confirmedAt=None,
        backendWired=False,
    )


@router.post("/deposit/initiate")
async def deposit_initiate(body: SovereignPayload):
    sqga_audit("NcdPortal", "ncd.deposit.initiate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("ncd.deposit.initiate")


@router.get("/withdrawals")
async def withdrawals():
    return _ok(service="NCD", withdrawals=[], total=0, pending=0, processed=0)


@router.get("/withdrawals/{ref}")
async def withdrawal_detail(ref: str):
    return _ok(
        service="NCD",
        ref=ref,
        found=False,
        status="UNKNOWN",
        currency=None,
        amount=0,
        processedAt=None,
        backendWired=False,
    )


@router.post("/withdrawal/initiate")
async def withdrawal_initiate(body: SovereignPayload):
    sqga_audit(
        "NcdPortal", "ncd.withdrawal.initiate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("ncd.withdrawal.initiate")


@router.post("/withdrawal/{ref}/approve")
async def withdrawal_approve(ref: str, body: SovereignPayload):
    sqga_audit("NcdPortal", "ncd.withdrawal.approve", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("ncd.withdrawal.approve")


@router.get("/corridors")
async def corridors():
    return _ok(service="NCD", corridors=[], totalActive=0)


@router.get("/rails/status")
async def rails_status():
    return _ok(
        service="NCD",
        swiftRail="UNKNOWN",
        rtgsRail="UNKNOWN",
        achRail="UNKNOWN",
        cryptoRail="UNKNOWN",
        backendWired=False,
    )


@router.get("/nostro/positions")
async def nostro_positions():
    return _ok(service="NCD", positions=[], totalCurrencies=0, totalValueUSD=0)


@router.get("/certifications")
async def certifications():
    return _ok(service="NCD", certifications=[], pendingCount=0, issuedToday=0)


@router.post("/certification/issue")
async def certification_issue(body: SovereignPayload):
    sqga_audit(
        "NcdPortal", "ncd.certification.issue", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("ncd.certification.issue")


@router.get("/reporting/summary")
async def reporting_summary():
    return _ok(
        service="NCD",
        period="daily",
        date=datetime.now(timezone.utc).date().isoformat(),
        netFlowUSD=0,
        depositsUSD=0,
        withdrawalsUSD=0,
        successRate=None,
        backendWired=False,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("NcdPortal", "ncd.lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("ncd.lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("NcdPortal", "ncd.gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("ncd.gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "NcdPortal", "ncd.cross_integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("ncd.cross_integration.sync")
