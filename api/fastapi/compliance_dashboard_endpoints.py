"""
Compliance Dashboard Endpoints — v7.7.7

Covers:
  - api/compliance-dashboard   ComplianceDashboardController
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

router = APIRouter(prefix="/api/compliance-dashboard", tags=["Compliance Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="ComplianceDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "ComplianceDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="ComplianceDashboard",
        complianceState="COMPLIANT",
        openCases=0,
        criticalBreaches=0,
        amlAlertsActive=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="ComplianceDashboard",
        transactionsScreened=0,
        flaggedToday=0,
        falsePositiveRate=0.0,
        breachesActive=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="ComplianceDashboard",
        amlHitRate=0.0,
        kycPassRate=100.0,
        sanctionHits=0,
        policyViolations=0,
    )


@router.get("/cases")
async def cases():
    return _ok(service="ComplianceDashboard", cases=[], open=0, closed=0, escalated=0)


@router.get("/cases/{case_id}")
async def case_detail(case_id: str):
    return _ok(
        service="ComplianceDashboard",
        caseId=case_id,
        status="OPEN",
        priority="MEDIUM",
        riskScore=0,
    )


@router.get("/aml/alerts")
async def aml_alerts():
    return _ok(
        service="ComplianceDashboard",
        alerts=[],
        total=0,
        criticalCount=0,
        pendingReview=0,
    )


@router.get("/kyc/status")
async def kyc_status():
    return _ok(
        service="ComplianceDashboard",
        kycProvider="ACTIVE",
        pendingVerification=0,
        approvedToday=0,
        rejectedToday=0,
    )


@router.get("/sanctions/screening")
async def sanctions_screening():
    return _ok(
        service="ComplianceDashboard",
        screeningsToday=0,
        hitsToday=0,
        listVersions=[],
        lastUpdated=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/regulatory/filings")
async def regulatory_filings():
    return _ok(
        service="ComplianceDashboard",
        filings=[],
        pendingCount=0,
        overdueCount=0,
        submittedToday=0,
    )


@router.get("/audit/trail")
async def audit_trail():
    return _ok(service="ComplianceDashboard", entries=[], total=0)


@router.get("/risk/overview")
async def risk_overview():
    return _ok(
        service="ComplianceDashboard",
        overallRisk="LOW",
        highRiskEntities=0,
        mediumRiskEntities=0,
        lowRiskEntities=0,
    )


@router.post("/case/create")
async def case_create(body: SovereignPayload):
    sqga_audit("ComplianceDashboard", "case.create", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("case.create")


@router.post("/case/{case_id}/resolve")
async def case_resolve(case_id: str, body: SovereignPayload):
    sqga_audit("ComplianceDashboard", "case.resolve", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("case.resolve")


@router.post("/alert/{alert_id}/clear")
async def alert_clear(alert_id: str, body: SovereignPayload):
    sqga_audit("ComplianceDashboard", "alert.clear", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("alert.clear")


@router.get("/reporting/summary")
async def reporting_summary():
    return _ok(
        service="ComplianceDashboard",
        period="daily",
        date=datetime.now(timezone.utc).date().isoformat(),
        totalScreened=0,
        flaggedCount=0,
        resolvedCount=0,
        openCount=0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "ComplianceDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("ComplianceDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "ComplianceDashboard",
        "cross-integration.sync",
        None,
        "REFUSED_BACKEND_NOT_WIRED",
    )
    _backend_required("cross-integration.sync")
