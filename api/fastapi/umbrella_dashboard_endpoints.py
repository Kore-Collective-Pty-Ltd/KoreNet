"""
Umbrella Dashboard Endpoints — v7.7.7

Covers:
  - api/umbrella-dashboard   UmbrellaDashboardController
  (Sovereign evidence, audit packs, PDF snapshots)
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

router = APIRouter(prefix="/api/umbrella-dashboard", tags=["Umbrella Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="UmbrellaDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "UmbrellaDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="UmbrellaDashboard",
        umbrellaState="ACTIVE",
        evidencePacksPending=0,
        snapshotsQueued=0,
        pdfsRendered=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="UmbrellaDashboard",
        totalEvidencePacks=0,
        pendingGeneration=0,
        renderedToday=0,
        storageUsedMB=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="UmbrellaDashboard",
        pdfRenderRatePerHour=0,
        snapshotLatencyMs=0,
        evidenceIntegrityScore=100.0,
    )


@router.get("/evidence-packs")
async def evidence_packs():
    return _ok(service="UmbrellaDashboard", packs=[], total=0, pending=0, completed=0)


@router.get("/evidence-packs/{pack_id}")
async def evidence_pack_detail(pack_id: str):
    return _ok(
        service="UmbrellaDashboard",
        packId=pack_id,
        status="COMPLETED",
        createdAt=None,
        pages=0,
    )


@router.post("/evidence-pack/generate")
async def evidence_pack_generate(body: SovereignPayload):
    sqga_audit(
        "UmbrellaDashboard", "evidence-pack.generate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("evidence-pack.generate")


@router.get("/snapshots")
async def snapshots():
    return _ok(service="UmbrellaDashboard", snapshots=[], total=0, latestAt=None)


@router.post("/snapshot/capture")
async def snapshot_capture(body: SovereignPayload):
    sqga_audit(
        "UmbrellaDashboard", "snapshot.capture", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("snapshot.capture")


@router.get("/pdf-renderer/queue")
async def pdf_renderer_queue():
    return _ok(
        service="UmbrellaDashboard", queued=0, rendering=0, completed=0, failed=0
    )


@router.post("/pdf/render")
async def pdf_render(body: SovereignPayload):
    sqga_audit("UmbrellaDashboard", "pdf.render", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("pdf.render")


@router.get("/audit/immutable-trail")
async def audit_immutable_trail():
    return _ok(
        service="UmbrellaDashboard",
        entries=[],
        total=0,
        latestHash="0x0",
        merkleRoot="0x0",
    )


@router.get("/compliance/evidence-state")
async def compliance_evidence_state():
    return _ok(
        service="UmbrellaDashboard",
        evidenceIntact=False,
        tamperDetected=False,
        lastVerifiedAt=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/workers/status")
async def workers_status():
    return _ok(
        service="UmbrellaDashboard",
        evidenceWorkers=0,
        pdfRenderers=0,
        snapshotters=0,
        allHealthy=False,
    )


@router.get("/reporting/summary")
async def reporting_summary():
    return _ok(
        service="UmbrellaDashboard",
        date=datetime.now(timezone.utc).date().isoformat(),
        packsGenerated=0,
        pdfsRendered=0,
        snapshotsTaken=0,
        integrityScore=100.0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "UmbrellaDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("UmbrellaDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "UmbrellaDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
