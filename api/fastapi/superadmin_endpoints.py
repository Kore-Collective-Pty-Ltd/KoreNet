"""
Super Admin Endpoints — v7.7.7

Covers:
  - api/superadmin        SuperAdminController  (sovereign platform supreme authority)
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request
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
    return _ok(service="SuperAdmin", state="LIVE", authority="SUPREME")


@superadmin_router.get("/readiness")
async def superadmin_readiness():
    return {"ready": True, "service": "SuperAdmin"}


@superadmin_router.get("/status")
async def superadmin_status():
    return _ok(
        service="SuperAdmin",
        platformState="LIVE",
        tenantsActive=0,
        emergencyStopArmed=False,
        globalMaintenanceMode=False,
    )


@superadmin_router.get("/overview")
async def superadmin_overview():
    return _ok(
        service="SuperAdmin",
        platformVersion=VERSION,
        tenantsProvisioned=0,
        totalUsers=0,
        totalBanks=0,
        totalCorridors=0,
        sovereignEnforcement="ACTIVE",
    )


# Platform controls
@superadmin_router.post("/platform/emergency-stop")
async def superadmin_platform_emergency_stop(body: SovereignPayload):
    return _ok(emergencyStop=True, platformHalted=True, service="SuperAdmin")


@superadmin_router.post("/platform/resume")
async def superadmin_platform_resume(body: SovereignPayload):
    return _ok(resumed=True, platformState="LIVE", service="SuperAdmin")


@superadmin_router.get("/platform/config")
async def superadmin_platform_config():
    return _ok(service="SuperAdmin", config={}, version=VERSION)


@superadmin_router.put("/platform/config")
async def superadmin_platform_config_update(body: SovereignPayload):
    return _ok(updated=True, service="SuperAdmin")


# Tier overrides
@superadmin_router.post("/tier/override")
async def superadmin_tier_override(body: SovereignPayload):
    return _ok(tierOverridden=True, service="SuperAdmin")


# Global metrics and corridors
@superadmin_router.get("/global/metrics")
async def superadmin_global_metrics():
    return _ok(
        service="SuperAdmin",
        globalTransactionVolume=0,
        globalSettlementVolume=0,
        activeCorridors=0,
        uptimePercent=100.0,
    )


@superadmin_router.get("/global/corridors")
async def superadmin_global_corridors():
    return _ok(service="SuperAdmin", corridors=[], totalActive=0)


@superadmin_router.post("/global/maintenance/enable")
async def superadmin_global_maintenance_enable(body: SovereignPayload):
    return _ok(globalMaintenanceMode=True, service="SuperAdmin")


@superadmin_router.post("/global/maintenance/disable")
async def superadmin_global_maintenance_disable(body: SovereignPayload):
    return _ok(globalMaintenanceMode=False, service="SuperAdmin")


# Tenants
@superadmin_router.get("/tenants")
async def superadmin_tenants():
    return _ok(service="SuperAdmin", tenants=[], total=0)


@superadmin_router.post("/tenants/provision")
async def superadmin_tenant_provision(body: SovereignPayload):
    return _ok(
        tenantId=f"TNT-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}",
        provisioned=True,
        service="SuperAdmin",
    )


@superadmin_router.put("/tenants/{tenant_id}")
async def superadmin_tenant_update(tenant_id: str, body: SovereignPayload):
    return _ok(tenantId=tenant_id, updated=True, service="SuperAdmin")


@superadmin_router.post("/tenants/{tenant_id}/suspend")
async def superadmin_tenant_suspend(tenant_id: str, body: SovereignPayload):
    return _ok(tenantId=tenant_id, suspended=True, service="SuperAdmin")


@superadmin_router.post("/tenants/{tenant_id}/activate")
async def superadmin_tenant_activate(tenant_id: str, body: SovereignPayload):
    return _ok(tenantId=tenant_id, activated=True, service="SuperAdmin")


# Security
@superadmin_router.get("/security/keys")
async def superadmin_security_keys():
    return _ok(service="SuperAdmin", keyCount=0, rotationDue=False)


@superadmin_router.post("/security/key-rotation")
async def superadmin_security_key_rotation(body: SovereignPayload):
    return _ok(
        rotationId=f"ROT-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}",
        triggered=True,
        service="SuperAdmin",
    )


# Compliance
@superadmin_router.get("/compliance/overview")
async def superadmin_compliance_overview():
    return _ok(
        service="SuperAdmin",
        pciDssStatus="COMPLIANT",
        gdprStatus="COMPLIANT",
        amlStatus="COMPLIANT",
        overallStatus="COMPLIANT",
    )


@superadmin_router.post("/compliance/override")
async def superadmin_compliance_override(body: SovereignPayload):
    return _ok(
        overrideId=f"COV-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}",
        applied=True,
        service="SuperAdmin",
    )


@superadmin_router.post("/lick/authenticate")
async def superadmin_lick_authenticate(body: SovereignPayload):
    return _ok(authenticated=True, lickVerified=True, service="SuperAdmin")


@superadmin_router.post("/uv/visibility")
async def superadmin_uv_visibility(body: SovereignPayload):
    return _ok(visible=True, uvVerified=True, service="SuperAdmin")


@superadmin_router.post("/gfo/execute")
async def superadmin_gfo_execute(body: SovereignPayload):
    return _ok(gfoExecuted=True, service="SuperAdmin")


@superadmin_router.post("/cross-integration/sync")
async def superadmin_cross_integration_sync(body: SovereignPayload):
    return _ok(
        synced=True,
        targets=["KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL", "MasterVault"],
        service="SuperAdmin",
    )


@superadmin_router.post("/orchestrator/execute")
async def superadmin_orchestrator_execute(body: SovereignPayload):
    return _ok(executed=True, workflow="complete", escrowContract=True, koreRouter=True, service="SuperAdmin")


# ---------------------------------------------------------------------------
# Combined router exported for main.py
# ---------------------------------------------------------------------------
router = APIRouter(dependencies=[Depends(_fail_closed)])
router.include_router(superadmin_router)
