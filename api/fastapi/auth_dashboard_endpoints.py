"""
Auth Dashboard Endpoints — v7.7.7

Covers:
  - api/auth-dashboard   AuthDashboardController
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


_MODULE_DOMAIN = domain_from_module("auth_dashboard_endpoints")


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

router = APIRouter(prefix="/api/auth-dashboard", tags=["Auth Dashboard"])


@router.get("/health")
async def health():
    return live_health("AuthDashboard", "auth_dashboard_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("AuthDashboard", "auth_dashboard_endpoints")


@router.get("/status")
async def status():
    return _live("AuthDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("AuthDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("AuthDashboard", "metrics")


@router.get("/sessions/active")
async def sessions_active():
    return _live("AuthDashboard", "sessions/active")


@router.get("/sessions/{session_id}")
async def session_detail(session_id: str):
    return _live("AuthDashboard", "sessions/{session_id}", session_id=session_id)


@router.post("/sessions/{session_id}/revoke")
async def session_revoke(session_id: str, body: SovereignPayload):
    return _live_post(
        "AuthDashboard",
        "sessions/{session_id}/revoke",
        body=body,
        session_id=session_id,
    )


@router.get("/tokens/active")
async def tokens_active():
    return _live("AuthDashboard", "tokens/active")


@router.post("/tokens/revoke-all")
async def tokens_revoke_all(body: SovereignPayload):
    return _live_post("AuthDashboard", "tokens/revoke-all", body=body)


@router.get("/mfa/status")
async def mfa_status():
    return _live("AuthDashboard", "mfa/status")


@router.get("/identity/providers")
async def identity_providers():
    return _live("AuthDashboard", "identity/providers")


@router.get("/workload-identity/status")
async def workload_identity_status():
    return _live("AuthDashboard", "workload-identity/status")


@router.get("/rbac/overview")
async def rbac_overview():
    return _live("AuthDashboard", "rbac/overview")


@router.get("/audit/access-log")
async def audit_access_log():
    return _live("AuthDashboard", "audit/access-log")


@router.post("/user/{user_id}/lock")
async def user_lock(user_id: str, body: SovereignPayload):
    return _live_post(
        "AuthDashboard", "user/{user_id}/lock", body=body, user_id=user_id
    )


@router.post("/user/{user_id}/unlock")
async def user_unlock(user_id: str, body: SovereignPayload):
    return _live_post(
        "AuthDashboard", "user/{user_id}/unlock", body=body, user_id=user_id
    )


@router.get("/reporting/security-summary")
async def reporting_security_summary():
    return _live("AuthDashboard", "reporting/security-summary")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("AuthDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("AuthDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("AuthDashboard", "cross-integration/sync", body=body)
