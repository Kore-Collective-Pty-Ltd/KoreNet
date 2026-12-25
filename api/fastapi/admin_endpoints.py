"""
Admin Endpoints — v7.7.7

Covers:
  - api/admin             AdminController  (platform administration)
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


_MODULE_DOMAIN = domain_from_module("admin_endpoints")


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


def _backend_required(operation: str) -> Dict[str, Any]:
    # FAIL-CLOSED (MACHINE LAW): no admin backend/store is wired; refuse to
    # fabricate a successful admin state-change. literal 503 (defensive).
    raise HTTPException(
        status_code=503,
        detail={
            "error": "admin_backend_not_wired",
            "operation": operation,
            "message": "This admin operation cannot be performed: no backend is connected.",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


# ---------------------------------------------------------------------------
# Admin — api/admin  (AdminController)
# ---------------------------------------------------------------------------
admin_router = APIRouter(prefix="/api/admin", tags=["Admin"])


@admin_router.get("/health")
async def admin_health():
    return live_health("Admin", "admin_endpoints")


@admin_router.get("/readiness")
async def admin_readiness():
    return live_readiness("Admin", "admin_endpoints")


@admin_router.get("/status")
async def admin_status():
    return _live("Admin", "status")


# Users
@admin_router.get("/users")
async def admin_users():
    return _live("Admin", "users")


@admin_router.post("/users/create")
async def admin_user_create(body: SovereignPayload):
    return _live_post("Admin", "users/create", body=body)


@admin_router.get("/users/{user_id}")
async def admin_user_get(user_id: str):
    return _live("Admin", "users/{user_id}", user_id=user_id)


@admin_router.put("/users/{user_id}")
async def admin_user_update(user_id: str, body: SovereignPayload):
    return _live_post("Admin", "users/{user_id}", body=body, user_id=user_id)


@admin_router.delete("/users/{user_id}")
async def admin_user_delete(user_id: str):
    return _live_post("Admin", "users/{user_id}", user_id=user_id)


@admin_router.post("/users/{user_id}/activate")
async def admin_user_activate(user_id: str, body: SovereignPayload):
    return _live_post("Admin", "users/{user_id}/activate", body=body, user_id=user_id)


@admin_router.post("/users/{user_id}/deactivate")
async def admin_user_deactivate(user_id: str, body: SovereignPayload):
    return _live_post("Admin", "users/{user_id}/deactivate", body=body, user_id=user_id)


# Roles
@admin_router.get("/roles")
async def admin_roles():
    return _live("Admin", "roles")


@admin_router.post("/roles/assign")
async def admin_role_assign(body: SovereignPayload):
    return _live_post("Admin", "roles/assign", body=body)


@admin_router.post("/roles/revoke")
async def admin_role_revoke(body: SovereignPayload):
    return _live_post("Admin", "roles/revoke", body=body)


# Banks
@admin_router.get("/banks")
async def admin_banks():
    return _live("Admin", "banks")


@admin_router.post("/banks/onboard")
async def admin_bank_onboard(body: SovereignPayload):
    return _live_post("Admin", "banks/onboard", body=body)


@admin_router.put("/banks/{bank_code}")
async def admin_bank_update(bank_code: str, body: SovereignPayload):
    return _live_post("Admin", "banks/{bank_code}", body=body, bank_code=bank_code)


# Audit
@admin_router.get("/audit/logs")
async def admin_audit_logs():
    return _live("Admin", "audit/logs")


@admin_router.get("/audit/logs/{log_id}")
async def admin_audit_log(log_id: str):
    return _live("Admin", "audit/logs/{log_id}", log_id=log_id)


# System configuration
@admin_router.get("/system/config")
async def admin_system_config():
    return _live("Admin", "system/config")


@admin_router.put("/system/config")
async def admin_system_config_update(body: SovereignPayload):
    return _live_post("Admin", "system/config", body=body)


@admin_router.post("/system/maintenance/enable")
async def admin_maintenance_enable(body: SovereignPayload):
    return _live_post("Admin", "system/maintenance/enable", body=body)


@admin_router.post("/system/maintenance/disable")
async def admin_maintenance_disable(body: SovereignPayload):
    return _live_post("Admin", "system/maintenance/disable", body=body)


@admin_router.post("/notifications/broadcast")
async def admin_notifications_broadcast(body: SovereignPayload):
    return _live_post("Admin", "notifications/broadcast", body=body)


@admin_router.post("/lick/authenticate")
async def admin_lick_authenticate(body: SovereignPayload):
    return _live_post("Admin", "lick/authenticate", body=body)


@admin_router.post("/uv/visibility")
async def admin_uv_visibility(body: SovereignPayload):
    return _live_post("Admin", "uv/visibility", body=body)


@admin_router.post("/gfo/execute")
async def admin_gfo_execute(body: SovereignPayload):
    return _live_post("Admin", "gfo/execute", body=body)


@admin_router.post("/cross-integration/sync")
async def admin_cross_integration_sync(body: SovereignPayload):
    return _live_post("Admin", "cross-integration/sync", body=body)


@admin_router.post("/orchestrator/execute")
async def admin_orchestrator_execute(body: SovereignPayload):
    return _live_post("Admin", "orchestrator/execute", body=body)


# ---------------------------------------------------------------------------
# Combined router exported for main.py
# ---------------------------------------------------------------------------
from sqga_audit import sqga_audit

router = APIRouter()
router.include_router(admin_router)
