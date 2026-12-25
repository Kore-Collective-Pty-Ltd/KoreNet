"""KoreAudit Dashboard Endpoints — v7.7.7"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from korenet_infrastructure.api.dashboard_live import (domain_from_module,
                                                       live_action_ok,
                                                       live_health, live_ok,
                                                       live_readiness)
from pydantic import BaseModel

VERSION = "7.7.7"


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


_MODULE_DOMAIN = domain_from_module("koreaudit_endpoints")


def _live(service: str, route: str, **kwargs):
    return live_ok(service, _MODULE_DOMAIN, route, version=VERSION, **kwargs)


def _live_post(service: str, route: str, body=None, **kwargs):
    params = dict(kwargs)
    if body is not None:
        params["body"] = body.model_dump() if hasattr(body, "model_dump") else body
    return live_action_ok(service, _MODULE_DOMAIN, route, version=VERSION, **params)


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
    return live_health("KoreAudit", "koreaudit")


@router.get("/readiness")
async def readiness():
    return live_readiness("KoreAudit", "koreaudit")


@router.get("/status")
async def status():
    return _live("KoreAudit", "status")


@router.get("/overview")
async def overview():
    return _live("KoreAudit", "overview")


@router.get("/metrics")
async def metrics():
    return _live("KoreAudit", "metrics")


@router.get("/trail")
async def trail():
    return _live("KoreAudit", "trail")


@router.get("/trail/{event_id}")
async def trail_event(event_id: str):
    return _live("KoreAudit", "trail/{event_id}", event_id=event_id)


@router.get("/alerts")
async def alerts():
    return _live("KoreAudit", "alerts")


@router.get("/alerts/{alert_id}")
async def alert_detail(alert_id: str):
    return _live("KoreAudit", "alerts/{alert_id}", alert_id=alert_id)


@router.get("/reports")
async def reports():
    return _live("KoreAudit", "reports")


@router.get("/reports/{report_id}")
async def report_detail(report_id: str):
    return _live("KoreAudit", "reports/{report_id}", report_id=report_id)


@router.get("/merkle/verify")
async def merkle_verify():
    return _live("KoreAudit", "merkle/verify")


@router.get("/scribe/status")
async def scribe_status():
    return _live("KoreAudit", "scribe/status")


@router.get("/compliance/posture")
async def compliance_posture():
    return _live("KoreAudit", "compliance/posture")


@router.post("/event/record")
async def event_record(body: SovereignPayload):
    return _live_post("KoreAudit", "event/record", body=body)


@router.post("/alert/{alert_id}/acknowledge")
async def alert_acknowledge(alert_id: str, body: SovereignPayload):
    return _live_post(
        "KoreAudit", "alert/{alert_id}/acknowledge", body=body, alert_id=alert_id
    )


@router.post("/report/generate")
async def report_generate(body: SovereignPayload):
    return _live_post("KoreAudit", "report/generate", body=body)


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("KoreAudit", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("KoreAudit", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("KoreAudit", "cross-integration/sync", body=body)
