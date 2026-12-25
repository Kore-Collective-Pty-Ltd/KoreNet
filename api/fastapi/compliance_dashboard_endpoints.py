"""
Compliance Dashboard Endpoints — v7.7.7

Covers:
  - api/compliance-dashboard   ComplianceDashboardController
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


_MODULE_DOMAIN = domain_from_module("compliance_dashboard_endpoints")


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

router = APIRouter(prefix="/api/compliance-dashboard", tags=["Compliance Dashboard"])


@router.get("/health")
async def health():
    return live_health("ComplianceDashboard", "compliance_dashboard_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("ComplianceDashboard", "compliance_dashboard_endpoints")


@router.get("/status")
async def status():
    return _live("ComplianceDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("ComplianceDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("ComplianceDashboard", "metrics")


@router.get("/cases")
async def cases():
    return _live("ComplianceDashboard", "cases")


@router.get("/cases/{case_id}")
async def case_detail(case_id: str):
    return _live("ComplianceDashboard", "cases/{case_id}", case_id=case_id)


@router.get("/aml/alerts")
async def aml_alerts():
    return _live("ComplianceDashboard", "aml/alerts")


@router.get("/kyc/status")
async def kyc_status():
    return _live("ComplianceDashboard", "kyc/status")


@router.get("/sanctions/screening")
async def sanctions_screening():
    return _live("ComplianceDashboard", "sanctions/screening")


@router.get("/regulatory/filings")
async def regulatory_filings():
    return _live("ComplianceDashboard", "regulatory/filings")


@router.get("/audit/trail")
async def audit_trail():
    return _live("ComplianceDashboard", "audit/trail")


@router.get("/risk/overview")
async def risk_overview():
    return _live("ComplianceDashboard", "risk/overview")


@router.post("/case/create")
async def case_create(body: SovereignPayload):
    return _live_post("ComplianceDashboard", "case/create", body=body)


@router.post("/case/{case_id}/resolve")
async def case_resolve(case_id: str, body: SovereignPayload):
    return _live_post(
        "ComplianceDashboard", "case/{case_id}/resolve", body=body, case_id=case_id
    )


@router.post("/alert/{alert_id}/clear")
async def alert_clear(alert_id: str, body: SovereignPayload):
    return _live_post(
        "ComplianceDashboard", "alert/{alert_id}/clear", body=body, alert_id=alert_id
    )


@router.get("/reporting/summary")
async def reporting_summary():
    return _live("ComplianceDashboard", "reporting/summary")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("ComplianceDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("ComplianceDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("ComplianceDashboard", "cross-integration/sync", body=body)
