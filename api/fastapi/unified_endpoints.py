"""
Unified Dashboard Endpoints — v7.7.7

Covers:
  - api/unified           UnifiedController  (cross-module aggregated intelligence)
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, status
from korenet_infrastructure.api.dashboard_live import (domain_from_module,
                                                       live_action_ok,
                                                       live_health, live_ok,
                                                       live_readiness)
from korenet_infrastructure.api.unified_live import (_service_health_matrix,
                                                     build_fleet_summary,
                                                     build_unified_dashboard,
                                                     build_unified_metrics,
                                                     build_unified_overview,
                                                     build_unified_status)
from pydantic import BaseModel

VERSION = "7.7.7"

_MODULE_DOMAIN = domain_from_module("unified_endpoints")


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


def _live_post(service: str, route: str, body=None, **kwargs):
    params = dict(kwargs)
    if body is not None:
        params["body"] = body.model_dump() if hasattr(body, "model_dump") else body
    return live_action_ok(service, _MODULE_DOMAIN, route, version=VERSION, **params)


unified_router = APIRouter(prefix="/api/unified", tags=["Unified"])


@unified_router.get("/registry")
async def unified_registry():
    from korenet_infrastructure.api.unified_api_registry import \
        discover_external_router_modules

    modules = discover_external_router_modules()
    return _ok(
        service="Unified",
        routerModules=modules,
        moduleCount=len(modules),
        gateway="KoreNet.API->FastAPI",
    )


@unified_router.get("/health")
async def unified_health():
    return live_health("Unified", "unified")


@unified_router.get("/readiness")
async def unified_readiness():
    return live_readiness("Unified", "unified")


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
    return live_ok("Unified", _MODULE_DOMAIN, "settlement/summary", version=VERSION)


@unified_router.get("/payments/summary")
async def unified_payments_summary():
    return live_ok("Unified", _MODULE_DOMAIN, "payments/summary", version=VERSION)


@unified_router.get("/corridors/summary")
async def unified_corridors_summary():
    return live_ok("Unified", _MODULE_DOMAIN, "corridors/summary", version=VERSION)


@unified_router.get("/fleet/summary")
async def unified_fleet_summary():
    return _ok(service="Unified", **build_fleet_summary())


@unified_router.post("/cross-module/sync")
async def unified_cross_module_sync(body: SovereignPayload):
    return _live_post("Unified", "cross-module/sync", body=body)


@unified_router.post("/broadcast")
async def unified_broadcast(body: SovereignPayload):
    result = _live_post("Unified", "broadcast", body=body)
    result["broadcastId"] = (
        f"UBC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"
    )
    return result


@unified_router.get("/reporting/consolidated")
async def unified_reporting_consolidated():
    overview = build_unified_overview()
    metrics = build_unified_metrics()
    return _ok(
        service="Unified",
        period=datetime.now(timezone.utc).date().isoformat(),
        settlement=overview.get("settlement", {}),
        treasury=overview.get("treasury", {}),
        compliance=overview.get("compliance", {}),
        operations=metrics,
    )


@unified_router.post("/search")
async def unified_search(body: SovereignPayload):
    from korenet_infrastructure.services.transaction_search import \
        TransactionSearchEngine

    payload = body.model_dump() if hasattr(body, "model_dump") else body.dict()
    query = payload.get("query") or payload.get("q") or ""
    engine = TransactionSearchEngine()
    results = engine.search(query) if query and hasattr(engine, "search") else []
    return _ok(
        service="Unified",
        results=results,
        total=len(results) if isinstance(results, list) else 0,
    )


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
    return _live_post("Unified", "lick/authenticate", body=body)


@unified_router.post("/uv/visibility")
async def unified_uv_visibility(body: SovereignPayload):
    return _live_post("Unified", "uv/visibility", body=body)


@unified_router.post("/gfo/execute")
async def unified_gfo_execute(body: SovereignPayload):
    return _live_post("Unified", "gfo/execute", body=body)


@unified_router.post("/cross-integration/sync")
async def unified_cross_integration_sync(body: SovereignPayload):
    return _live_post("Unified", "cross-integration/sync", body=body)


@unified_router.post("/orchestrator/execute")
async def unified_orchestrator_execute(body: SovereignPayload):
    return _live_post("Unified", "orchestrator/execute", body=body)


router = APIRouter()
router.include_router(unified_router)
