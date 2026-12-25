"""
GlobalMesh Dashboard Endpoints — v7.7.7

Covers:
  - api/globalmesh-dashboard   GlobalMeshDashboardController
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


_MODULE_DOMAIN = domain_from_module("globalmesh_dashboard_endpoints")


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

router = APIRouter(prefix="/api/globalmesh-dashboard", tags=["GlobalMesh Dashboard"])


@router.get("/health")
async def health():
    return live_health("GlobalMeshDashboard", "globalmesh-dashboard")


@router.get("/readiness")
async def readiness():
    return live_readiness("GlobalMeshDashboard", "globalmesh-dashboard")


@router.get("/status")
async def status():
    return _live("GlobalMeshDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("GlobalMeshDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("GlobalMeshDashboard", "metrics")


@router.get("/nodes")
async def nodes():
    return _live("GlobalMeshDashboard", "nodes")


@router.get("/nodes/{node_id}")
async def node_detail(node_id: str):
    return _live("GlobalMeshDashboard", "nodes/{node_id}", node_id=node_id)


@router.get("/routes")
async def routes():
    return _live("GlobalMeshDashboard", "routes")


@router.get("/corridors/mesh")
async def corridors_mesh():
    return _live("GlobalMeshDashboard", "corridors/mesh")


@router.get("/service-discovery/status")
async def service_discovery_status():
    return _live("GlobalMeshDashboard", "service-discovery/status")


@router.get("/distributed-state/sync")
async def distributed_state_sync():
    return _live("GlobalMeshDashboard", "distributed-state/sync")


@router.get("/satellite/mesh")
async def satellite_mesh():
    return _live("GlobalMeshDashboard", "satellite/mesh")


@router.get("/topology")
async def topology():
    return _live("GlobalMeshDashboard", "topology")


@router.post("/node/{node_id}/reconnect")
async def node_reconnect(node_id: str, body: SovereignPayload):
    return _live_post(
        "GlobalMeshDashboard", "node/{node_id}/reconnect", body=body, node_id=node_id
    )


@router.get("/reporting/network-summary")
async def reporting_network_summary():
    return _live("GlobalMeshDashboard", "reporting/network-summary")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("GlobalMeshDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("GlobalMeshDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("GlobalMeshDashboard", "cross-integration/sync", body=body)
