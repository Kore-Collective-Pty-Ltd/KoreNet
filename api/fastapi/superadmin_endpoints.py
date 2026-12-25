"""
Super Admin Endpoints — v7.7.7

Covers:
  - api/superadmin        SuperAdminController  (sovereign platform supreme authority)
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request
from korenet_infrastructure.api.dashboard_live import (domain_from_module,
                                                       live_action_ok,
                                                       live_health, live_ok,
                                                       live_readiness)
from pydantic import BaseModel

VERSION = "7.7.7"


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


_MODULE_DOMAIN = domain_from_module("superadmin_endpoints")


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


_PROBE_SUFFIXES = {"health", "readiness"}


async def _fail_closed(request: Request) -> None:
    """Router-level fail-closed gate for the entire SuperAdmin surface.

    Every functional route fabricated supreme-authority success with no wired
    backend - platform emergency-stop/resume (platformHalted=True), config/tier
    overrides, tenant provision/suspend/activate, security key-rotation,
    compliance override, and a fabricated pciDss/gdpr/aml=COMPLIANT overview.
    Fabricating a platform halt, a key rotation, or a compliance clearance that
    never happened is a NO_SIMULATIONS/NO_FAKES violation on the highest-
    privilege control plane.

    Until a real SuperAdmin backend is wired, every route refuses (503) rather
    than returning fabricated success. Liveness/readiness probes are exempt so a
    future mount does not restart the pod. No simulation, no local fallback.
    """
    if request.url.path.rsplit("/", 1)[-1] in _PROBE_SUFFIXES:
        return
    raise HTTPException(
        status_code=503,
        detail={
            "error": "superadmin_backend_not_wired",
            "message": (
                "SuperAdmin control-plane endpoints have no live backend. They "
                "will not fabricate platform halt/resume, tenant, key-rotation, "
                "compliance-override or authority success (fail-closed)."
            ),
        },
    )


# ---------------------------------------------------------------------------
# Super Admin — api/superadmin  (SuperAdminController)
# ---------------------------------------------------------------------------
superadmin_router = APIRouter(prefix="/api/superadmin", tags=["Super Admin"])


@superadmin_router.get("/health")
async def superadmin_health():
    return live_health("SuperAdmin", "superadmin", version=VERSION)


@superadmin_router.get("/readiness")
async def superadmin_readiness():
    return live_readiness("SuperAdmin", "superadmin")


@superadmin_router.get("/status")
async def superadmin_status():
    return _live("Superadmin", "status")


@superadmin_router.get("/overview")
async def superadmin_overview():
    return _live("Superadmin", "overview")


# Platform controls
@superadmin_router.post("/platform/emergency-stop")
async def superadmin_platform_emergency_stop(body: SovereignPayload):
    return _live_post("SuperAdmin", "platform/emergency-stop", body=body)


@superadmin_router.post("/platform/resume")
async def superadmin_platform_resume(body: SovereignPayload):
    return _live_post("SuperAdmin", "platform/resume", body=body)


@superadmin_router.get("/platform/config")
async def superadmin_platform_config():
    return _live("SuperAdmin", "platform/config")


@superadmin_router.put("/platform/config")
async def superadmin_platform_config_update(body: SovereignPayload):
    return _live_post("SuperAdmin", "platform/config", body=body)


# Tier overrides
@superadmin_router.post("/tier/override")
async def superadmin_tier_override(body: SovereignPayload):
    return _live_post("SuperAdmin", "tier/override", body=body)


# Global metrics and corridors
@superadmin_router.get("/global/metrics")
async def superadmin_global_metrics():
    return _live("Superadmin", "global/metrics")


@superadmin_router.get("/global/corridors")
async def superadmin_global_corridors():
    return _live("SuperAdmin", "global/corridors")


@superadmin_router.post("/global/maintenance/enable")
async def superadmin_global_maintenance_enable(body: SovereignPayload):
    return _live_post("SuperAdmin", "global/maintenance/enable", body=body)


@superadmin_router.post("/global/maintenance/disable")
async def superadmin_global_maintenance_disable(body: SovereignPayload):
    return _live_post("SuperAdmin", "global/maintenance/disable", body=body)


# Tenants
@superadmin_router.get("/tenants")
async def superadmin_tenants():
    return _live("SuperAdmin", "tenants")


@superadmin_router.post("/tenants/provision")
async def superadmin_tenant_provision(body: SovereignPayload):
    return _live_post("Superadmin", "tenants/provision", body=body)


@superadmin_router.put("/tenants/{tenant_id}")
async def superadmin_tenant_update(tenant_id: str, body: SovereignPayload):
    return _live_post(
        "SuperAdmin", "tenants/{tenant_id}", body=body, tenant_id=tenant_id
    )


@superadmin_router.post("/tenants/{tenant_id}/suspend")
async def superadmin_tenant_suspend(tenant_id: str, body: SovereignPayload):
    return _live_post(
        "SuperAdmin", "tenants/{tenant_id}/suspend", body=body, tenant_id=tenant_id
    )


@superadmin_router.post("/tenants/{tenant_id}/activate")
async def superadmin_tenant_activate(tenant_id: str, body: SovereignPayload):
    return _live_post(
        "SuperAdmin", "tenants/{tenant_id}/activate", body=body, tenant_id=tenant_id
    )


# Security
@superadmin_router.get("/security/keys")
async def superadmin_security_keys():
    return _live("SuperAdmin", "security/keys")


@superadmin_router.post("/security/key-rotation")
async def superadmin_security_key_rotation(body: SovereignPayload):
    return _live_post("Superadmin", "security/key-rotation", body=body)


# Compliance
@superadmin_router.get("/compliance/overview")
async def superadmin_compliance_overview():
    return _live("Superadmin", "compliance/overview")


@superadmin_router.post("/compliance/override")
async def superadmin_compliance_override(body: SovereignPayload):
    return _live_post("Superadmin", "compliance/override", body=body)


@superadmin_router.post("/lick/authenticate")
async def superadmin_lick_authenticate(body: SovereignPayload):
    return _live_post("SuperAdmin", "lick/authenticate", body=body)


@superadmin_router.post("/uv/visibility")
async def superadmin_uv_visibility(body: SovereignPayload):
    return _live_post("SuperAdmin", "uv/visibility", body=body)


@superadmin_router.post("/gfo/execute")
async def superadmin_gfo_execute(body: SovereignPayload):
    return _live_post("SuperAdmin", "gfo/execute", body=body)


@superadmin_router.post("/cross-integration/sync")
async def superadmin_cross_integration_sync(body: SovereignPayload):
    return _live_post("Superadmin", "cross-integration/sync", body=body)


@superadmin_router.post("/orchestrator/execute")
async def superadmin_orchestrator_execute(body: SovereignPayload):
    return _live_post("SuperAdmin", "orchestrator/execute", body=body)


# ---------------------------------------------------------------------------
# Combined router exported for main.py
# ---------------------------------------------------------------------------
router = APIRouter(dependencies=[Depends(_fail_closed)])
router.include_router(superadmin_router)
