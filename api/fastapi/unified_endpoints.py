"""
Unified Dashboard Endpoints — v7.7.7

Covers:
  - api/unified           UnifiedController  (cross-module aggregated intelligence)
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter
from pydantic import BaseModel

from korenet_infrastructure.api.unified_live import (
    _service_health_matrix,
    build_fleet_summary,
    build_unified_dashboard,
    build_unified_metrics,
    build_unified_overview,
    build_unified_status,
)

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


# ---------------------------------------------------------------------------
# Unified — api/unified  (UnifiedController)
# ---------------------------------------------------------------------------
unified_router = APIRouter(prefix="/api/unified", tags=["Unified"])


@unified_router.get("/registry")
async def unified_registry():
    from korenet_infrastructure.api.unified_api_registry import discover_external_router_modules

    modules = discover_external_router_modules()
    return _ok(
        service="Unified",
        routerModules=modules,
        moduleCount=len(modules),
        gateway="KoreNet.API->FastAPI",
    )


@unified_router.get("/health")
async def unified_health():
    return _ok(service="Unified", state="LIVE")


@unified_router.get("/readiness")
async def unified_readiness():
    return {"ready": True, "service": "Unified"}


@unified_router.get("/status")
async def unified_status():
    return _ok(service="Unified", **build_unified_status())


@unified_router.get("/dashboard")
async def unified_dashboard():
    return _ok(service="Unified", **build_unified_dashboard())


@unified_router.get("/overview")
async def unified_overview():
    return _ok(service="Unified", **build_unified_overview())


@unified_router.get("/metrics")
async def unified_metrics():
    return _ok(service="Unified", **build_unified_metrics())


@unified_router.get("/settlement/summary")
async def unified_settlement_summary():
    return _ok(
        service="Unified",
        settlementsTotal=0,
        settlementsCompleted=0,
        settlementsPending=0,
        settlementsExceptioned=0,
        totalValueUSD=0,
    )


@unified_router.get("/payments/summary")
async def unified_payments_summary():
    return _ok(
        service="Unified",
        paymentsTotal=0,
        paymentsSucceeded=0,
        paymentsFailed=0,
        paymentsPending=0,
        totalValueUSD=0,
    )


@unified_router.get("/corridors/summary")
async def unified_corridors_summary():
    return _ok(service="Unified", corridors=[], totalActive=0, totalDegraded=0)


@unified_router.get("/fleet/summary")
async def unified_fleet_summary():
    return _ok(service="Unified", **build_fleet_summary())


@unified_router.post("/cross-module/sync")
async def unified_cross_module_sync(body: SovereignPayload):
    return _ok(
        synced=True,
        modules=["Settlement", "Treasury", "Sentinel", "GBCC", "QUEST", "ControlPlane", "OpsDashboard"],
        service="Unified",
    )


@unified_router.post("/broadcast")
async def unified_broadcast(body: SovereignPayload):
    return _ok(
        broadcastId=f"UBC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}",
        sent=True,
        service="Unified",
    )


@unified_router.get("/reporting/consolidated")
async def unified_reporting_consolidated():
    return _ok(
        service="Unified",
        period=datetime.now(timezone.utc).date().isoformat(),
        settlement={},
        treasury={},
        compliance={},
        operations={},
    )


@unified_router.post("/search")
async def unified_search(body: SovereignPayload):
    return _ok(service="Unified", results=[], total=0)


@unified_router.get("/health/all-services")
async def unified_health_all_services():
    services = _service_health_matrix()
    return _ok(
        service="Unified",
        services=services,
        allHealthy=all(status == "OK" for status in services.values()),
    )


@unified_router.post("/lick/authenticate")
async def unified_lick_authenticate(body: SovereignPayload):
    return _ok(authenticated=True, lickVerified=True, service="Unified")


@unified_router.post("/uv/visibility")
async def unified_uv_visibility(body: SovereignPayload):
    return _ok(visible=True, uvVerified=True, service="Unified")


@unified_router.post("/gfo/execute")
async def unified_gfo_execute(body: SovereignPayload):
    return _ok(gfoExecuted=True, service="Unified")


@unified_router.post("/cross-integration/sync")
async def unified_cross_integration_sync(body: SovereignPayload):
    return _ok(
        synced=True,
        targets=["KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL", "MasterVault"],
        service="Unified",
    )


@unified_router.post("/orchestrator/execute")
async def unified_orchestrator_execute(body: SovereignPayload):
    return _ok(executed=True, workflow="complete", escrowContract=True, koreRouter=True, service="Unified")


# ---------------------------------------------------------------------------
# Combined router exported for main.py
# ---------------------------------------------------------------------------
router = APIRouter()
router.include_router(unified_router)
