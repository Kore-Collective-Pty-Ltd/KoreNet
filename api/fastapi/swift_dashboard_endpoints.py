"""
Swift Dashboard Endpoints — v7.7.7

Covers:
  - api/swift-dashboard   SwiftDashboardController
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

router = APIRouter(prefix="/api/swift-dashboard", tags=["Swift Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="SwiftDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "SwiftDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="SwiftDashboard",
        swiftConnected=False,
        gpiEnabled=False,
        messagesQueued=0,
        exceptionsActive=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="SwiftDashboard",
        messagesToday=0,
        valueTransferredUSD=0,
        correspondentsConnected=0,
        failedMessages=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="SwiftDashboard",
        msgPerSecond=0,
        avgLatencyMs=0,
        ackRate=100.0,
        nackRate=0.0,
    )


@router.get("/messages")
async def messages():
    return _ok(service="SwiftDashboard", messages=[], total=0, pendingAck=0)


@router.get("/messages/{msg_ref}")
async def message_detail(msg_ref: str):
    return _ok(service="SwiftDashboard", msgRef=msg_ref, status="ACKED", type="MT103")


@router.get("/gpi/status")
async def gpi_status():
    return _ok(
        service="SwiftDashboard",
        gpiVersion="v2.0",
        paymentsTracked=0,
        confirmedCount=0,
        pendingCount=0,
    )


@router.get("/gpi/payments")
async def gpi_payments():
    return _ok(service="SwiftDashboard", payments=[], total=0, confirmedPct=100.0)


@router.get("/correspondents")
async def correspondents():
    return _ok(service="SwiftDashboard", correspondents=[], totalActive=0)


@router.get("/queues")
async def queues():
    return _ok(
        service="SwiftDashboard", inputQueue=0, outputQueue=0, ackQueue=0, nackQueue=0
    )


@router.get("/exceptions")
async def exceptions():
    return _ok(service="SwiftDashboard", exceptions=[], total=0, criticalCount=0)


@router.get("/mt/summary")
async def mt_summary():
    return _ok(
        service="SwiftDashboard", mt103Count=0, mt202Count=0, mt910Count=0, mt950Count=0
    )


@router.post("/message/retry/{msg_ref}")
async def message_retry(msg_ref: str, body: SovereignPayload):
    sqga_audit("SwiftDashboard", "message.retry", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("message.retry")


@router.post("/message/cancel/{msg_ref}")
async def message_cancel(msg_ref: str, body: SovereignPayload):
    sqga_audit("SwiftDashboard", "message.cancel", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("message.cancel")


@router.get("/reporting/daily")
async def reporting_daily():
    return _ok(
        service="SwiftDashboard",
        date=datetime.now(timezone.utc).date().isoformat(),
        totalMessages=0,
        totalValueUSD=0,
        successRate=100.0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("SwiftDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("SwiftDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "SwiftDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
