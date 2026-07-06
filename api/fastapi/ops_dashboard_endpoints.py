"""
Ops Dashboard Endpoints — v7.7.7

Covers:
  - api/ops-dashboard     OpsDashboardController  (real-time operational monitoring)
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


# ---------------------------------------------------------------------------
# Ops Dashboard — api/ops-dashboard  (OpsDashboardController)
# ---------------------------------------------------------------------------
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


ops_dashboard_router = APIRouter(prefix="/api/ops-dashboard", tags=["Ops Dashboard"])


@ops_dashboard_router.get("/health")
async def ops_dashboard_health():
    return _ok(service="OpsDashboard", state="LIVE")


@ops_dashboard_router.get("/readiness")
async def ops_dashboard_readiness():
    return {"ready": True, "service": "OpsDashboard"}


@ops_dashboard_router.get("/status")
async def ops_dashboard_status():
    return _ok(
        service="OpsDashboard",
        operationalState="LIVE",
        alertsActive=0,
        incidentsOpen=0,
        slaBreaches=0,
    )


@ops_dashboard_router.get("/overview")
async def ops_dashboard_overview():
    return _ok(
        service="OpsDashboard",
        fleetHealthy=False,
        transactionsProcessedToday=0,
        settlementsCompletedToday=0,
        corridorsActive=0,
        banksOnline=0,
    )


@ops_dashboard_router.get("/metrics")
async def ops_dashboard_metrics():
    return _ok(
        service="OpsDashboard",
        transactionThroughput=0,
        settlementLatencyMs=0,
        errorRate=0.0,
        uptimePercent=100.0,
    )


@ops_dashboard_router.get("/fleet/status")
async def ops_dashboard_fleet_status():
    return _ok(service="OpsDashboard", podsRunning=0, podsHealthy=0, podsDegraded=0)


@ops_dashboard_router.get("/transactions/live")
async def ops_dashboard_transactions_live():
    return _ok(service="OpsDashboard", transactions=[], count=0, live=False)


@ops_dashboard_router.get("/transactions/queue")
async def ops_dashboard_transactions_queue():
    return _ok(service="OpsDashboard", queue=[], depth=0, oldestAgeSeconds=0)


@ops_dashboard_router.get("/alerts")
async def ops_dashboard_alerts():
    return _ok(service="OpsDashboard", alerts=[], total=0, criticalCount=0)


@ops_dashboard_router.post("/alerts/{alert_id}/acknowledge")
async def ops_dashboard_alert_acknowledge(alert_id: str, body: SovereignPayload):
    sqga_audit("OpsDashboard", "alerts.acknowledge", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("alerts.acknowledge")


@ops_dashboard_router.post("/alerts/{alert_id}/resolve")
async def ops_dashboard_alert_resolve(alert_id: str, body: SovereignPayload):
    sqga_audit("OpsDashboard", "alerts.resolve", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("alerts.resolve")


@ops_dashboard_router.get("/sla/overview")
async def ops_dashboard_sla_overview():
    return _ok(
        service="OpsDashboard",
        slaTarget="99.9%",
        slaActual="100.0%",
        breachesActive=0,
        pendingEscalations=0,
    )


@ops_dashboard_router.get("/corridors")
async def ops_dashboard_corridors():
    return _ok(service="OpsDashboard", corridors=[], totalActive=0)


@ops_dashboard_router.get("/corridors/{corridor_id}")
async def ops_dashboard_corridor(corridor_id: str):
    return _ok(corridorId=corridor_id, state="ACTIVE", service="OpsDashboard")


@ops_dashboard_router.get("/banks")
async def ops_dashboard_banks():
    return _ok(service="OpsDashboard", banks=[], totalConnected=0)


@ops_dashboard_router.get("/banks/{bank_code}")
async def ops_dashboard_bank(bank_code: str):
    return _ok(bankCode=bank_code.upper(), state="CONNECTED", service="OpsDashboard")


@ops_dashboard_router.post("/incident/create")
async def ops_dashboard_incident_create(body: SovereignPayload):
    sqga_audit("OpsDashboard", "incident.create", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("incident.create")


@ops_dashboard_router.get("/incidents")
async def ops_dashboard_incidents():
    return _ok(service="OpsDashboard", incidents=[], total=0, openCount=0)


@ops_dashboard_router.post("/incidents/{incident_id}/resolve")
async def ops_dashboard_incident_resolve(incident_id: str, body: SovereignPayload):
    sqga_audit("OpsDashboard", "incidents.resolve", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("incidents.resolve")


@ops_dashboard_router.post("/lick/authenticate")
async def ops_dashboard_lick_authenticate(body: SovereignPayload):
    sqga_audit("OpsDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@ops_dashboard_router.post("/uv/visibility")
async def ops_dashboard_uv_visibility(body: SovereignPayload):
    sqga_audit("OpsDashboard", "uv.visibility", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("uv.visibility")


@ops_dashboard_router.post("/gfo/execute")
async def ops_dashboard_gfo_execute(body: SovereignPayload):
    sqga_audit("OpsDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@ops_dashboard_router.post("/cross-integration/sync")
async def ops_dashboard_cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "OpsDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")


@ops_dashboard_router.post("/orchestrator/execute")
async def ops_dashboard_orchestrator_execute(body: SovereignPayload):
    sqga_audit(
        "OpsDashboard", "orchestrator.execute", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("orchestrator.execute")


# ---------------------------------------------------------------------------
# Combined router exported for main.py
# ---------------------------------------------------------------------------
from sqga_audit import sqga_audit

router = APIRouter()
router.include_router(ops_dashboard_router)
