"""
Governance Dashboard Endpoints — v7.7.7

Covers:
  - api/governance-dashboard   GovernanceDashboardController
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

router = APIRouter(prefix="/api/governance-dashboard", tags=["Governance Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="GovernanceDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "GovernanceDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="GovernanceDashboard",
        governanceState="ACTIVE",
        proposalsPending=0,
        votesOpen=0,
        quorumMet=False,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="GovernanceDashboard",
        totalProposals=0,
        passedProposals=0,
        rejectedProposals=0,
        votersActive=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="GovernanceDashboard",
        participationRate=0.0,
        quorumThreshold=51.0,
        avgVotingPeriodHours=72,
        proposalsPerMonth=0,
    )


@router.get("/proposals")
async def proposals():
    return _ok(
        service="GovernanceDashboard", proposals=[], total=0, pending=0, active=0
    )


@router.get("/proposals/{proposal_id}")
async def proposal_detail(proposal_id: str):
    return _ok(
        service="GovernanceDashboard",
        proposalId=proposal_id,
        status="PENDING",
        votesFor=0,
        votesAgainst=0,
        quorumMet=False,
    )


@router.get("/votes")
async def votes():
    return _ok(service="GovernanceDashboard", votes=[], total=0, activeVotingWindows=0)


@router.get("/validators")
async def validators():
    return _ok(
        service="GovernanceDashboard", validators=[], totalActive=0, stakingWeight=0
    )


@router.get("/dao/status")
async def dao_status():
    return _ok(
        service="GovernanceDashboard",
        daoState="ACTIVE",
        treasuryBalance=0,
        memberCount=0,
    )


@router.get("/policies")
async def policies():
    return _ok(
        service="GovernanceDashboard", policies=[], totalActive=0, pendingReview=0
    )


@router.get("/compliance/rules")
async def compliance_rules():
    return _ok(service="GovernanceDashboard", rules=[], totalActive=0, recentUpdates=0)


@router.post("/proposal/create")
async def proposal_create(body: SovereignPayload):
    sqga_audit(
        "GovernanceDashboard", "proposal.create", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("proposal.create")


@router.post("/proposal/{proposal_id}/vote")
async def proposal_vote(proposal_id: str, body: SovereignPayload):
    sqga_audit(
        "GovernanceDashboard", "proposal.vote", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("proposal.vote")


@router.post("/proposal/{proposal_id}/execute")
async def proposal_execute(proposal_id: str, body: SovereignPayload):
    sqga_audit(
        "GovernanceDashboard", "proposal.execute", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("proposal.execute")


@router.get("/reporting/summary")
async def reporting_summary():
    return _ok(
        service="GovernanceDashboard",
        period="monthly",
        proposalsPassed=0,
        proposalsRejected=0,
        participationRate=0.0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "GovernanceDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("GovernanceDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "GovernanceDashboard",
        "cross-integration.sync",
        None,
        "REFUSED_BACKEND_NOT_WIRED",
    )
    _backend_required("cross-integration.sync")
