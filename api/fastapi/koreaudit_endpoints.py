"""KoreAudit Dashboard Endpoints — v7.7.7"""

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
    """Fail-closed: no live KoreAudit backend (immutable trail store + Merkle
    verifier + Scribe writer) is wired, so the dashboard refuses to fabricate a
    successful audit write, acknowledgement, report generation, LICK auth or GFO
    execution. These return 503 until a real backend is connected - no simulated
    success, no fake event hash, no fabricated attestation."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "koreaudit_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live KoreAudit backend (immutable trail "
                "store + Merkle verifier). This endpoint will not fabricate "
                "success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/koreaudit", tags=["KoreAudit"])


@router.get("/health")
async def health():
    return _ok(service="KoreAudit", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "KoreAudit"}


@router.get("/status")
async def status():
    # No audit backend wired: report honest zero counts and an UNVERIFIED trail
    # state rather than fabricating IMMUTABLE_ACTIVE / trailIntegrity=True.
    return _ok(
        service="KoreAudit",
        auditState="UNVERIFIED",
        trailIntegrity=None,
        eventsToday=0,
        alertsOpen=0,
        backendWired=False,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="KoreAudit",
        totalEvents=0,
        todayEvents=0,
        criticalEvents=0,
        merkleRootValid=None,
        lastVerifiedAt=None,
        backendWired=False,
    )


@router.get("/metrics")
async def metrics():
    # integrityScore is unknown (not a fabricated perfect 100.0) with no backend.
    return _ok(
        service="KoreAudit",
        eventsPerHour=0,
        avgWriteMs=0,
        integrityScore=None,
        retentionDays=2557,
        backendWired=False,
    )


@router.get("/trail")
async def trail():
    return _ok(
        service="KoreAudit", events=[], total=0, merkleRoot=None, backendWired=False
    )


@router.get("/trail/{event_id}")
async def trail_event(event_id: str):
    # No trail store: honestly report the event was not found rather than
    # returning a fabricated shell with hash="0x0".
    return _ok(
        service="KoreAudit",
        eventId=event_id,
        found=False,
        type=None,
        actor=None,
        action=None,
        timestamp=None,
        hash=None,
        backendWired=False,
    )


@router.get("/alerts")
async def alerts():
    return _ok(service="KoreAudit", alerts=[], total=0, critical=0, high=0, medium=0)


@router.get("/alerts/{alert_id}")
async def alert_detail(alert_id: str):
    return _ok(
        service="KoreAudit", alertId=alert_id, found=False, severity=None, state=None
    )


@router.get("/reports")
async def reports():
    return _ok(service="KoreAudit", reports=[], available=0, lastGeneratedAt=None)


@router.get("/reports/{report_id}")
async def report_detail(report_id: str):
    return _ok(
        service="KoreAudit",
        reportId=report_id,
        found=False,
        type=None,
        generatedAt=None,
        pages=0,
    )


@router.get("/merkle/verify")
async def merkle_verify():
    # A verification endpoint must never claim verified=True with nothing to
    # verify. No backend -> verification is not established.
    return _ok(
        service="KoreAudit",
        merkleRoot=None,
        verified=None,
        chainConsistent=None,
        backendWired=False,
        reason="no_audit_backend_wired",
    )


@router.get("/scribe/status")
async def scribe_status():
    return _ok(
        service="KoreAudit",
        scribeState="UNKNOWN",
        writesQueued=0,
        writeLatencyMs=None,
        backendWired=False,
    )


@router.get("/compliance/posture")
async def compliance_posture():
    # Do not fabricate a COMPLIANT posture / framework attestations with no
    # evidence. Posture is UNKNOWN until a real compliance backend reports.
    return _ok(
        service="KoreAudit",
        posture="UNKNOWN",
        sox=None,
        gdpr=None,
        fatf=None,
        iso27001=None,
        lastAuditDate=None,
        backendWired=False,
    )


@router.post("/event/record")
async def event_record(body: SovereignPayload):
    sqga_audit("Koreaudit", "koreaudit.event.record", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("koreaudit.event.record")


@router.post("/alert/{alert_id}/acknowledge")
async def alert_acknowledge(alert_id: str, body: SovereignPayload):
    sqga_audit(
        "Koreaudit", "koreaudit.alert.acknowledge", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("koreaudit.alert.acknowledge")


@router.post("/report/generate")
async def report_generate(body: SovereignPayload):
    sqga_audit(
        "Koreaudit", "koreaudit.report.generate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("koreaudit.report.generate")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "Koreaudit", "koreaudit.lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("koreaudit.lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("Koreaudit", "koreaudit.gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("koreaudit.gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "Koreaudit",
        "koreaudit.cross_integration.sync",
        None,
        "REFUSED_BACKEND_NOT_WIRED",
    )
    _backend_required("koreaudit.cross_integration.sync")
