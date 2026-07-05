"""Unified Business Suite aggregator - single index, health and dashboard rollup.

Exposes ``/api/v1/suite`` as the canonical catalogue of every business module
(name, domain, API prefix, health + dashboard endpoints, portal homepage path),
plus an aggregate health probe and a cross-module dashboard rollup so the portal
and operational agents can render the whole suite from one call.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List

from fastapi import APIRouter

from . import SUITE_NAME, SUITE_VERSION
from .core import get_cache, redis_configured
from ..business_module_base import SOVEREIGN_TIERS, utc_now

router = APIRouter(prefix="/api/v1/suite", tags=["Business Suite - Unified"])


# Canonical module registry. ``home`` is the portal route; ``dashboard`` /
# ``health`` are unified-API endpoints. ``count`` returns live entity count.
def _modules() -> List[Dict[str, Any]]:
    from . import bpm_router, finance_router, fleet_router, hr_router
    from . import accounting_router, driver_router, intranet_router
    from . import neobank_router, ticketing_router, workspace_router

    return [
        {"key": "bpm", "name": "Business Process Management", "domain": "bpm.korenet.cloud",
         "prefix": "/api/v1/bpm", "home": "/bpm",
         "health": "/api/v1/bpm/health", "dashboard": "/api/v1/bpm/dashboard",
         "count": bpm_router._INSTANCES.count},
        {"key": "workspace", "name": "Workspace", "domain": "workspace.korenet.cloud",
         "prefix": "/api/v1/workspace", "home": "/workspace",
         "health": "/api/v1/workspace/health", "dashboard": "/api/v1/workspace/dashboard",
         "count": workspace_router._WORKSPACES.count},
        {"key": "intranet", "name": "Intranet", "domain": "intranet.korenet.cloud",
         "prefix": "/api/v1/intranet", "home": "/intranet",
         "health": "/api/v1/intranet/health", "dashboard": "/api/v1/intranet/dashboard",
         "count": intranet_router._ANNOUNCEMENTS.count},
        {"key": "neobank", "name": "Neobank", "domain": "morrisonbank.korenet.cloud",
         "prefix": "/api/v1/neobank", "home": "/neobank",
         "health": "/api/v1/neobank/health", "dashboard": "/api/v1/neobank/dashboard",
         "count": neobank_router._ACCOUNTS.count},
        {"key": "pmo", "name": "Project Management Office", "domain": "pmo.korenet.cloud",
         "prefix": "/api/v1/pmo", "home": "/pmo",
         "health": "/api/v1/projects/health", "dashboard": "/api/v1/pmo/dashboard",
         "count": None},
        {"key": "ticketing", "name": "Ticketing", "domain": "support.korenet.cloud",
         "prefix": "/api/v1/ticketing", "home": "/ticketing",
         "health": "/api/v1/ticketing/health", "dashboard": "/api/v1/ticketing/dashboard",
         "count": ticketing_router._TICKETS.count},
        {"key": "hr", "name": "Human Resources", "domain": "hr.korenet.cloud",
         "prefix": "/api/v1/hr", "home": "/hr",
         "health": "/api/v1/hr/health", "dashboard": "/api/v1/hr/dashboard",
         "count": hr_router._EMPLOYEES.count},
        {"key": "accounting", "name": "Accounting", "domain": "accounting.korenet.cloud",
         "prefix": "/api/v1/accounting", "home": "/accounting",
         "health": "/api/v1/accounting/health", "dashboard": "/api/v1/accounting/dashboard",
         "count": accounting_router._ACCOUNTS.count},
        {"key": "finance", "name": "Finance", "domain": "finance.korenet.cloud",
         "prefix": "/api/v1/finance", "home": "/finance",
         "health": "/api/v1/finance/health", "dashboard": "/api/v1/finance/dashboard",
         "count": finance_router._INVOICES.count},
        {"key": "fleet", "name": "Fleet Management", "domain": "fleet.korenet.cloud",
         "prefix": "/api/v1/fleet", "home": "/fleet",
         "health": "/api/v1/fleet/health", "dashboard": "/api/v1/fleet/dashboard",
         "count": fleet_router._VEHICLES.count},
        {"key": "driver", "name": "Driver Management", "domain": "drivers.korenet.cloud",
         "prefix": "/api/v1/drivers", "home": "/drivers",
         "health": "/api/v1/drivers/health", "dashboard": "/api/v1/drivers/dashboard/summary",
         "count": driver_router._DRIVERS.count},
    ]


def _public_modules() -> List[Dict[str, Any]]:
    out = []
    for m in _modules():
        item = {k: v for k, v in m.items() if k != "count"}
        out.append(item)
    return out


@router.get("")
def suite_index() -> Dict[str, Any]:
    return {
        "suite": SUITE_NAME,
        "version": SUITE_VERSION,
        "tiers": SOVEREIGN_TIERS,
        "swagger": "/api/docs",
        "modules": _public_modules(),
        "module_count": len(_public_modules()),
        "timestamp": utc_now(),
    }


@router.get("/health")
def suite_health() -> Dict[str, Any]:
    members = []
    healthy = 0
    for m in _modules():
        try:
            count = m["count"]() if callable(m.get("count")) else None
            members.append({"key": m["key"], "status": "ok", "entities": count})
            healthy += 1
        except Exception as exc:  # noqa: BLE001
            members.append({"key": m["key"], "status": "degraded", "reason": str(exc)[:160]})
    try:
        from .life import life_status
        from .integration import get_mesh

        life = life_status()
        mesh = get_mesh().health(probe=False)
        life_summary = {"rule": life["rule"], "mode": life["mode"],
                        "state": life["state"], "enforced": life["enforced"]}
        mesh_summary = {"transports": mesh["transports"],
                        "targetsConfigured": mesh["targetsConfigured"],
                        "targetCount": mesh["targetCount"]}
    except Exception as exc:  # noqa: BLE001
        life_summary = {"status": "degraded", "reason": str(exc)[:160]}
        mesh_summary = {"status": "degraded"}
    return {
        "status": "ok" if healthy == len(members) else "degraded",
        "healthy": healthy,
        "total": len(members),
        "modules": members,
        "life": life_summary,
        "mesh": mesh_summary,
        "redisCache": get_cache().info(),
        "serviceBus": "configured" if __import__("os").environ.get("SERVICE_BUS_CONNECTION_STRING") else "unset",
        "timestamp": utc_now(),
    }


@router.get("/life")
def suite_life() -> Dict[str, Any]:
    """KoreNet = LIFE invariant status for the whole suite.

    Every state-changing business event is LIFE-stamped (LICK-anchored) and, in
    enforce mode, gated fail-closed through the canonical PNR preflight before it
    can persist. This endpoint reports the current LIFE state and mode.
    """
    from .life import life_status

    return {**life_status(), "timestamp": utc_now()}


@router.get("/integration")
def suite_integration(probe: bool = False) -> Dict[str, Any]:
    """Unified sovereign integration mesh: transports + ecosystem registry.

    Pass ``?probe=true`` to actively health-probe every registered target
    (FastPass, Eternal Gateway, LIFE Orchestrator, PNR, Treasury, Settlement,
    Governance, Risk, Compliance, Standards, Monitoring, Validation, Copilot,
    Teams/Graph, Entra, KoreOracle, Sentinel). Probing is best-effort and never
    affects the data path.
    """
    from .integration import get_mesh

    return {**get_mesh().health(probe=probe), "timestamp": utc_now()}


@router.get("/cache")
def suite_cache() -> Dict[str, Any]:
    """Azure Cache for Redis status + hit/miss/error counters for the suite.

    Caching is best-effort and applied across every module: projected module
    state (via EntityStore) and raw event streams (Neobank ledger, Accounting
    journals) are read-through cached and invalidated on every write.
    """
    cache = get_cache()
    return {
        "configured": redis_configured(),
        "reachable": cache.ping(),
        "stats": cache.info(),
        "ttlSeconds": int(__import__("os").environ.get("BUSINESS_SUITE_CACHE_TTL", "30")),
        "scope": "all-modules",
        "timestamp": utc_now(),
    }


@router.get("/dashboard")
def suite_dashboard() -> Dict[str, Any]:
    from . import bpm_router, finance_router, fleet_router, hr_router
    from . import accounting_router, driver_router, intranet_router
    from . import neobank_router, ticketing_router, workspace_router

    builders: Dict[str, Callable[[], Dict[str, Any]]] = {
        "bpm": bpm_router.bpm_dashboard,
        "workspace": workspace_router.workspace_dashboard,
        "intranet": intranet_router.intranet_dashboard,
        "neobank": neobank_router.neobank_dashboard,
        "ticketing": ticketing_router.ticketing_dashboard,
        "hr": hr_router.hr_dashboard,
        "accounting": accounting_router.accounting_dashboard,
        "finance": finance_router.finance_dashboard,
        "fleet": fleet_router.fleet_dashboard,
        "driver": driver_router.driver_dashboard,
    }
    rollup: Dict[str, Any] = {}
    for key, fn in builders.items():
        try:
            rollup[key] = fn()
        except Exception as exc:  # noqa: BLE001
            rollup[key] = {"status": "degraded", "reason": str(exc)[:160]}
    return {"suite": SUITE_NAME, "modules": rollup, "timestamp": utc_now()}
