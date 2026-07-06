"""
Admin Endpoints — v7.7.7

Covers:
  - api/admin             AdminController  (platform administration)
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
    return _ok(service="Admin", state="LIVE")


@admin_router.get("/readiness")
async def admin_readiness():
    return {"ready": True, "service": "Admin"}


@admin_router.get("/status")
async def admin_status():
    return _ok(service="Admin", usersActive=0, banksManaged=0, maintenanceMode=False)


# Users
@admin_router.get("/users")
async def admin_users():
    return _ok(service="Admin", users=[], total=0)


@admin_router.post("/users/create")
async def admin_user_create(body: SovereignPayload):
    sqga_audit("Admin", "users/create", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("users/create")


@admin_router.get("/users/{user_id}")
async def admin_user_get(user_id: str):
    return _ok(userId=user_id, state="UNKNOWN", service="Admin")


@admin_router.put("/users/{user_id}")
async def admin_user_update(user_id: str, body: SovereignPayload):
    sqga_audit("Admin", "users/update", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("users/update")


@admin_router.delete("/users/{user_id}")
async def admin_user_delete(user_id: str):
    sqga_audit("Admin", "users/delete", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("users/delete")


@admin_router.post("/users/{user_id}/activate")
async def admin_user_activate(user_id: str, body: SovereignPayload):
    sqga_audit("Admin", "users/activate", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("users/activate")


@admin_router.post("/users/{user_id}/deactivate")
async def admin_user_deactivate(user_id: str, body: SovereignPayload):
    sqga_audit("Admin", "users/deactivate", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("users/deactivate")


# Roles
@admin_router.get("/roles")
async def admin_roles():
    return _ok(service="Admin", roles=[], total=0)


@admin_router.post("/roles/assign")
async def admin_role_assign(body: SovereignPayload):
    sqga_audit("Admin", "roles/assign", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("roles/assign")


@admin_router.post("/roles/revoke")
async def admin_role_revoke(body: SovereignPayload):
    sqga_audit("Admin", "roles/revoke", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("roles/revoke")


# Banks
@admin_router.get("/banks")
async def admin_banks():
    return _ok(service="Admin", banks=[], total=0)


@admin_router.post("/banks/onboard")
async def admin_bank_onboard(body: SovereignPayload):
    sqga_audit("Admin", "banks/onboard", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("banks/onboard")


@admin_router.put("/banks/{bank_code}")
async def admin_bank_update(bank_code: str, body: SovereignPayload):
    sqga_audit("Admin", "banks/update", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("banks/update")


# Audit
@admin_router.get("/audit/logs")
async def admin_audit_logs():
    return _ok(service="Admin", logs=[], total=0)


@admin_router.get("/audit/logs/{log_id}")
async def admin_audit_log(log_id: str):
    return _ok(logId=log_id, service="Admin")


# System configuration
@admin_router.get("/system/config")
async def admin_system_config():
    return _ok(service="Admin", config={}, version=VERSION)


@admin_router.put("/system/config")
async def admin_system_config_update(body: SovereignPayload):
    sqga_audit("Admin", "system/config", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("system/config")


@admin_router.post("/system/maintenance/enable")
async def admin_maintenance_enable(body: SovereignPayload):
    sqga_audit("Admin", "system/maintenance/enable", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("system/maintenance/enable")


@admin_router.post("/system/maintenance/disable")
async def admin_maintenance_disable(body: SovereignPayload):
    sqga_audit("Admin", "system/maintenance/disable", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("system/maintenance/disable")


@admin_router.post("/notifications/broadcast")
async def admin_notifications_broadcast(body: SovereignPayload):
    sqga_audit("Admin", "notifications/broadcast", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("notifications/broadcast")


@admin_router.post("/lick/authenticate")
async def admin_lick_authenticate(body: SovereignPayload):
    sqga_audit("Admin", "lick/authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("lick/authenticate")


@admin_router.post("/uv/visibility")
async def admin_uv_visibility(body: SovereignPayload):
    sqga_audit("Admin", "uv/visibility", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("uv/visibility")


@admin_router.post("/gfo/execute")
async def admin_gfo_execute(body: SovereignPayload):
    sqga_audit("Admin", "gfo/execute", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("gfo/execute")


@admin_router.post("/cross-integration/sync")
async def admin_cross_integration_sync(body: SovereignPayload):
    sqga_audit("Admin", "cross-integration/sync", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("cross-integration/sync")


@admin_router.post("/orchestrator/execute")
async def admin_orchestrator_execute(body: SovereignPayload):
    sqga_audit("Admin", "orchestrator/execute", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("orchestrator/execute")


# ---------------------------------------------------------------------------
# Combined router exported for main.py
# ---------------------------------------------------------------------------
from sqga_audit import sqga_audit

router = APIRouter()
router.include_router(admin_router)
