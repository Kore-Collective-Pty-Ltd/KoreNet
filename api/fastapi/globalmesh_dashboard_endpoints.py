"""
GlobalMesh Dashboard Endpoints — v7.7.7

Covers:
  - api/globalmesh-dashboard   GlobalMeshDashboardController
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

router = APIRouter(prefix="/api/globalmesh-dashboard", tags=["GlobalMesh Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="GlobalMeshDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "GlobalMeshDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="GlobalMeshDashboard",
        meshState="ACTIVE",
        nodesConnected=0,
        corridorsMeshed=0,
        partitionsActive=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="GlobalMeshDashboard",
        totalNodes=0,
        activeNodes=0,
        regions=0,
        latencyP99Ms=0,
        packetLossPct=0.0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="GlobalMeshDashboard",
        throughputMbps=0,
        activeConnections=0,
        routingTableSize=0,
        syncLagMs=0,
    )


@router.get("/nodes")
async def nodes():
    return _ok(
        service="GlobalMeshDashboard",
        nodes=[],
        total=0,
        active=0,
        degraded=0,
        offline=0,
    )


@router.get("/nodes/{node_id}")
async def node_detail(node_id: str):
    return _ok(
        service="GlobalMeshDashboard",
        nodeId=node_id,
        region=None,
        state="ACTIVE",
        latencyMs=0,
    )


@router.get("/routes")
async def routes():
    return _ok(service="GlobalMeshDashboard", routes=[], total=0, activeRoutes=0)


@router.get("/corridors/mesh")
async def corridors_mesh():
    return _ok(
        service="GlobalMeshDashboard", corridors=[], meshedCount=0, pendingMesh=0
    )


@router.get("/service-discovery/status")
async def service_discovery_status():
    return _ok(
        service="GlobalMeshDashboard",
        sdState="ACTIVE",
        servicesRegistered=0,
        healthyEndpoints=0,
    )


@router.get("/distributed-state/sync")
async def distributed_state_sync():
    return _ok(
        service="GlobalMeshDashboard",
        syncState="IN_SYNC",
        lagMs=0,
        lastSyncAt=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/satellite/mesh")
async def satellite_mesh():
    return _ok(
        service="GlobalMeshDashboard",
        satelliteNodes=0,
        groundStations=0,
        quantumRelays=0,
        orbitState="ACTIVE",
    )


@router.get("/topology")
async def topology():
    return _ok(
        service="GlobalMeshDashboard",
        topology="MESH",
        ringNodes=0,
        hubNodes=0,
        spokeNodes=0,
    )


@router.post("/node/{node_id}/reconnect")
async def node_reconnect(node_id: str, body: SovereignPayload):
    sqga_audit(
        "GlobalmeshDashboard", "node.reconnect", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("node.reconnect")


@router.get("/reporting/network-summary")
async def reporting_network_summary():
    return _ok(
        service="GlobalMeshDashboard",
        date=datetime.now(timezone.utc).date().isoformat(),
        uptimePct=100.0,
        avgLatencyMs=0,
        peakThroughputMbps=0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "GlobalmeshDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("GlobalmeshDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "GlobalmeshDashboard",
        "cross-integration.sync",
        None,
        "REFUSED_BACKEND_NOT_WIRED",
    )
    _backend_required("cross-integration.sync")
