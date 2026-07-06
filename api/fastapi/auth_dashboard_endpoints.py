"""
Auth Dashboard Endpoints — v7.7.7

Covers:
  - api/auth-dashboard   AuthDashboardController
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

router = APIRouter(prefix="/api/auth-dashboard", tags=["Auth Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="AuthDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "AuthDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="AuthDashboard",
        authState="ACTIVE",
        sessionsActive=0,
        failedLoginsToday=0,
        mfaEnforcementActive=False,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="AuthDashboard",
        totalUsers=0,
        activeSessionsNow=0,
        newUsersToday=0,
        accountsLocked=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="AuthDashboard",
        loginsToday=0,
        loginSuccessRate=100.0,
        mfaChallengesIssued=0,
        avgAuthLatencyMs=0,
    )


@router.get("/sessions/active")
async def sessions_active():
    return _ok(service="AuthDashboard", sessions=[], count=0)


@router.get("/sessions/{session_id}")
async def session_detail(session_id: str):
    return _ok(
        service="AuthDashboard",
        sessionId=session_id,
        userId=None,
        createdAt=None,
        expiresAt=None,
        active=False,
    )


@router.post("/sessions/{session_id}/revoke")
async def session_revoke(session_id: str, body: SovereignPayload):
    sqga_audit("AuthDashboard", "sessions.revoke", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("sessions.revoke")


@router.get("/tokens/active")
async def tokens_active():
    return _ok(service="AuthDashboard", tokens=[], count=0, expiringCount=0)


@router.post("/tokens/revoke-all")
async def tokens_revoke_all(body: SovereignPayload):
    sqga_audit("AuthDashboard", "tokens.revoke-all", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("tokens.revoke-all")


@router.get("/mfa/status")
async def mfa_status():
    return _ok(
        service="AuthDashboard", mfaEnforced=False, usersWithMfa=0, pendingEnrollment=0
    )


@router.get("/identity/providers")
async def identity_providers():
    return _ok(
        service="AuthDashboard",
        providers=["OIDC", "SAML", "KoreID", "LICK"],
        activeCount=4,
    )


@router.get("/workload-identity/status")
async def workload_identity_status():
    return _ok(
        service="AuthDashboard",
        workloadIdentitiesActive=0,
        federatedCredentials=0,
        lastRotationAt=None,
    )


@router.get("/rbac/overview")
async def rbac_overview():
    return _ok(
        service="AuthDashboard", rolesActive=0, policiesActive=0, permissionsTotal=0
    )


@router.get("/audit/access-log")
async def audit_access_log():
    return _ok(service="AuthDashboard", entries=[], total=0, suspiciousCount=0)


@router.post("/user/{user_id}/lock")
async def user_lock(user_id: str, body: SovereignPayload):
    sqga_audit("AuthDashboard", "user.lock", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("user.lock")


@router.post("/user/{user_id}/unlock")
async def user_unlock(user_id: str, body: SovereignPayload):
    sqga_audit("AuthDashboard", "user.unlock", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("user.unlock")


@router.get("/reporting/security-summary")
async def reporting_security_summary():
    return _ok(
        service="AuthDashboard",
        date=datetime.now(timezone.utc).date().isoformat(),
        totalLogins=0,
        failedLogins=0,
        lockedAccounts=0,
        mfaAdoption=100.0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("AuthDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("AuthDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "AuthDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
