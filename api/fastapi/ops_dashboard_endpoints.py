"""
Ops Dashboard Endpoints — v7.7.7

Covers:
  - api/ops-dashboard     OpsDashboardController  (real-time operational monitoring)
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


_MODULE_DOMAIN = domain_from_module("ops_dashboard_endpoints")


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
    return live_health("OpsDashboard", "ops-dashboard")


@ops_dashboard_router.get("/readiness")
async def ops_dashboard_readiness():
    return live_readiness("OpsDashboard", "ops-dashboard")


@ops_dashboard_router.get("/status")
async def ops_dashboard_status():
    return _live("OpsDashboard", "status")


@ops_dashboard_router.get("/overview")
async def ops_dashboard_overview():
    return _live("OpsDashboard", "overview")


@ops_dashboard_router.get("/metrics")
async def ops_dashboard_metrics():
    return _live("OpsDashboard", "metrics")


@ops_dashboard_router.get("/fleet/status")
async def ops_dashboard_fleet_status():
    return _live("OpsDashboard", "fleet/status")


@ops_dashboard_router.get("/transactions/live")
async def ops_dashboard_transactions_live():
    return _live("OpsDashboard", "transactions/live")


@ops_dashboard_router.get("/transactions/queue")
async def ops_dashboard_transactions_queue():
    return _live("OpsDashboard", "transactions/queue")


@ops_dashboard_router.get("/alerts")
async def ops_dashboard_alerts():
    return _live("OpsDashboard", "alerts")


@ops_dashboard_router.post("/alerts/{alert_id}/acknowledge")
async def ops_dashboard_alert_acknowledge(alert_id: str, body: SovereignPayload):
    return _live_post(
        "OpsDashboard", "alerts/{alert_id}/acknowledge", body=body, alert_id=alert_id
    )


@ops_dashboard_router.post("/alerts/{alert_id}/resolve")
async def ops_dashboard_alert_resolve(alert_id: str, body: SovereignPayload):
    return _live_post(
        "OpsDashboard", "alerts/{alert_id}/resolve", body=body, alert_id=alert_id
    )


@ops_dashboard_router.get("/sla/overview")
async def ops_dashboard_sla_overview():
    return _live("OpsDashboard", "sla/overview")


@ops_dashboard_router.get("/corridors")
async def ops_dashboard_corridors():
    return _live("OpsDashboard", "corridors")


@ops_dashboard_router.get("/corridors/{corridor_id}")
async def ops_dashboard_corridor(corridor_id: str):
    return _live("OpsDashboard", "corridors/{corridor_id}", corridor_id=corridor_id)


@ops_dashboard_router.get("/banks")
async def ops_dashboard_banks():
    return _live("OpsDashboard", "banks")


@ops_dashboard_router.get("/banks/{bank_code}")
async def ops_dashboard_bank(bank_code: str):
    return _live("OpsDashboard", "banks/{bank_code}", bank_code=bank_code)


@ops_dashboard_router.post("/incident/create")
async def ops_dashboard_incident_create(body: SovereignPayload):
    return _live_post("OpsDashboard", "incident/create", body=body)


@ops_dashboard_router.get("/incidents")
async def ops_dashboard_incidents():
    return _live("OpsDashboard", "incidents")


@ops_dashboard_router.post("/incidents/{incident_id}/resolve")
async def ops_dashboard_incident_resolve(incident_id: str, body: SovereignPayload):
    return _live_post(
        "OpsDashboard",
        "incidents/{incident_id}/resolve",
        body=body,
        incident_id=incident_id,
    )


@ops_dashboard_router.post("/lick/authenticate")
async def ops_dashboard_lick_authenticate(body: SovereignPayload):
    return _live_post("OpsDashboard", "lick/authenticate", body=body)


@ops_dashboard_router.post("/uv/visibility")
async def ops_dashboard_uv_visibility(body: SovereignPayload):
    return _live_post("OpsDashboard", "uv/visibility", body=body)


@ops_dashboard_router.post("/gfo/execute")
async def ops_dashboard_gfo_execute(body: SovereignPayload):
    return _live_post("OpsDashboard", "gfo/execute", body=body)


@ops_dashboard_router.post("/cross-integration/sync")
async def ops_dashboard_cross_integration_sync(body: SovereignPayload):
    return _live_post("OpsDashboard", "cross-integration/sync", body=body)


@ops_dashboard_router.post("/orchestrator/execute")
async def ops_dashboard_orchestrator_execute(body: SovereignPayload):
    return _live_post("OpsDashboard", "orchestrator/execute", body=body)


# ---------------------------------------------------------------------------
# Combined router exported for main.py
# ---------------------------------------------------------------------------
from sqga_audit import sqga_audit

router = APIRouter()
router.include_router(ops_dashboard_router)
