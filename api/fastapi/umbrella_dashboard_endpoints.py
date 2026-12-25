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
from korenet_infrastructure.api.dashboard_live import (domain_from_module,
                                                       live_action_ok,
                                                       live_health, live_ok,
                                                       live_readiness)
from pydantic import BaseModel

VERSION = "7.7.7"


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


_MODULE_DOMAIN = domain_from_module("umbrella_dashboard_endpoints")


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
    return live_health("UmbrellaDashboard", "umbrella-dashboard")


@router.get("/readiness")
async def readiness():
    return live_readiness("UmbrellaDashboard", "umbrella-dashboard")


@router.get("/status")
async def status():
    return _live("UmbrellaDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("UmbrellaDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("UmbrellaDashboard", "metrics")


@router.get("/evidence-packs")
async def evidence_packs():
    return _live("UmbrellaDashboard", "evidence-packs")


@router.get("/evidence-packs/{pack_id}")
async def evidence_pack_detail(pack_id: str):
    return _live("UmbrellaDashboard", "evidence-packs/{pack_id}", pack_id=pack_id)


@router.post("/evidence-pack/generate")
async def evidence_pack_generate(body: SovereignPayload):
    return _live_post("UmbrellaDashboard", "evidence-pack/generate", body=body)


@router.get("/snapshots")
async def snapshots():
    return _live("UmbrellaDashboard", "snapshots")


@router.post("/snapshot/capture")
async def snapshot_capture(body: SovereignPayload):
    return _live_post("UmbrellaDashboard", "snapshot/capture", body=body)


@router.get("/pdf-renderer/queue")
async def pdf_renderer_queue():
    return _live("UmbrellaDashboard", "pdf-renderer/queue")


@router.post("/pdf/render")
async def pdf_render(body: SovereignPayload):
    return _live_post("UmbrellaDashboard", "pdf/render", body=body)


@router.get("/audit/immutable-trail")
async def audit_immutable_trail():
    return _live("UmbrellaDashboard", "audit/immutable-trail")


@router.get("/compliance/evidence-state")
async def compliance_evidence_state():
    return _live("UmbrellaDashboard", "compliance/evidence-state")


@router.get("/workers/status")
async def workers_status():
    return _live("UmbrellaDashboard", "workers/status")


@router.get("/reporting/summary")
async def reporting_summary():
    return _live("UmbrellaDashboard", "reporting/summary")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("UmbrellaDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("UmbrellaDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("UmbrellaDashboard", "cross-integration/sync", body=body)
