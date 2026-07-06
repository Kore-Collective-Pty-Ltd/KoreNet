"""
Unified Dashboard Endpoints — v7.7.7

Covers:
  - api/unified           UnifiedController  (cross-module aggregated intelligence)
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, status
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
    # FAIL-CLOSED (MACHINE LAW): no backend is wired for this unified operation.
    # Refuse rather than fabricate a success / auth / execution result.
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={
            "error": "unified_backend_not_wired",
            "operation": operation,
            "message": (
                "This unified operation cannot be performed: no backend is "
                "connected. Refusing to fabricate a success result."
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


# ---------------------------------------------------------------------------
# Unified — api/unified  (UnifiedController)
# ---------------------------------------------------------------------------
unified_router = APIRouter(prefix="/api/unified", tags=["Unified"])


@unified_router.get("/health")
async def unified_health():
    return _ok(service="Unified", state="LIVE")


@unified_router.get("/readiness")
async def unified_readiness():
    return {"ready": True, "service": "Unified"}


@unified_router.get("/status")
async def unified_status():
    return _ok(
        service="Unified",
        platformState="UNKNOWN",
        modulesOnline=0,
        aggregationState="UNKNOWN",
    )


@unified_router.get("/dashboard")
async def unified_dashboard():
    return _ok(
        service="Unified",
        settlement={"state": "UNKNOWN", "pendingCount": 0},
        treasury={"state": "UNKNOWN", "liquidityState": "UNKNOWN"},
        sentinel={"state": "UNKNOWN", "alertsActive": 0},
        gbcc={"state": "UNKNOWN", "demandsActive": 0},
        quest={"state": "UNKNOWN"},
        controlPlane={"state": "UNKNOWN", "servicesHealthy": 0},
    )


@unified_router.get("/overview")
async def unified_overview():
    return _ok(
        service="Unified",
        corridorsActive=0,
        banksConnected=0,
        transactionsToday=0,
        settlementsToday=0,
        exceptionsOpen=0,
        slaBreachesActive=0,
        sovereignEnforcement="UNKNOWN",
    )


@unified_router.get("/metrics")
async def unified_metrics():
    return _ok(
        service="Unified",
        transactionThroughput=0,
        settlementLatencyMs=0,
        errorRate=0.0,
        uptimePercent=0.0,
        corridorUtilization=0.0,
        liquidityRatio=0.0,
    )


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
    return _ok(
        service="Unified", services=[], totalHealthy=0, totalDegraded=0, totalOffline=0
    )


@unified_router.post("/cross-module/sync")
async def unified_cross_module_sync(body: SovereignPayload):
    sqga_audit("Unified", "cross-module/sync", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("cross-module/sync")


@unified_router.post("/broadcast")
async def unified_broadcast(body: SovereignPayload):
    sqga_audit("Unified", "broadcast", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("broadcast")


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
    sqga_audit("Unified", "search", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("search")


@unified_router.get("/health/all-services")
async def unified_health_all_services():
    services = [
        "Settlement",
        "Treasury",
        "Sentinel",
        "GBCC",
        "QUEST",
        "ControlPlane",
        "OpsDashboard",
        "Admin",
        "LedgerCore",
        "KoreOrchestrator",
    ]
    return _ok(
        service="Unified",
        services={svc: "UNKNOWN" for svc in services},
        allHealthy=False,
    )


@unified_router.post("/lick/authenticate")
async def unified_lick_authenticate(body: SovereignPayload):
    sqga_audit("Unified", "lick/authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("lick/authenticate")


@unified_router.post("/uv/visibility")
async def unified_uv_visibility(body: SovereignPayload):
    sqga_audit("Unified", "uv/visibility", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("uv/visibility")


@unified_router.post("/gfo/execute")
async def unified_gfo_execute(body: SovereignPayload):
    sqga_audit("Unified", "gfo/execute", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("gfo/execute")


@unified_router.post("/cross-integration/sync")
async def unified_cross_integration_sync(body: SovereignPayload):
    sqga_audit("Unified", "cross-integration/sync", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("cross-integration/sync")


@unified_router.post("/orchestrator/execute")
async def unified_orchestrator_execute(body: SovereignPayload):
    sqga_audit("Unified", "orchestrator/execute", None, "REFUSED_BACKEND_NOT_WIRED")
    return _backend_required("orchestrator/execute")


# ---------------------------------------------------------------------------
# Combined router exported for main.py
# ---------------------------------------------------------------------------
from sqga_audit import sqga_audit

router = APIRouter()
router.include_router(unified_router)
