"""Africa Dashboard READ-ONLY API (GET only) for the deployed gateway app.

This mounts the *safe, read-only* subset of the Africa dashboard API
(``/api/africa-dashboard/*``) directly inside ``korenet_infrastructure/api`` so
it is guaranteed present in the gateway image and feeds the client-side fetches
made by the ``/africa-dashboard`` HTML page (``africa.korenet.cloud``).

Why a dedicated GET-only router instead of the external allowlist loader:
    ``api/fastapi/africa_dashboard_endpoints.py`` also defines state-changing
    POST actions (``/corridor/enable``, ``/lick/authenticate``, ``/gfo/execute``,
    ``/cross-integration/sync``). Those are backed by
    ``dashboard_live.live_action()`` which starts orchestration / cross-integration
    BPM workflows and carry **no authentication**. Mounting that router on the
    public gateway would expose unauthenticated sovereign-action endpoints —
    forbidden by KoreNet doctrine (never expose payment/settlement execution;
    fail-closed; OWASP). ``africa_dashboard_endpoints`` is therefore deliberately
    NOT added to the external-router allowlist in ``app.py``; this GET-only router
    serves the read-only subset instead.

Every handler here is read-only: ``live_ok`` / ``live_health`` /
``live_readiness`` resolve against a forced read-only PostgreSQL session, return
real canonical ``public.transactions`` counts, fail closed with
``ProductionLiveError`` in production, and fabricate nothing. Handler bodies
mirror the GET handlers of ``api/fastapi/africa_dashboard_endpoints.py`` exactly.
"""
from __future__ import annotations

from fastapi import APIRouter

from korenet_infrastructure.api.dashboard_live import (
    domain_from_module,
    live_health,
    live_ok,
    live_readiness,
)

VERSION = "7.7.7"

_MODULE_DOMAIN = domain_from_module("africa_dashboard_endpoints")

router = APIRouter(prefix="/api/africa-dashboard", tags=["Africa Dashboard (read-only)"])


def _live(service: str, route: str, **kwargs):
    return live_ok(service, _MODULE_DOMAIN, route, version=VERSION, **kwargs)


@router.get("/health")
async def health():
    return live_health("AfricaDashboard", "africa_dashboard_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("AfricaDashboard", "africa_dashboard_endpoints")


@router.get("/status")
async def status():
    return _live("AfricaDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("AfricaDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("AfricaDashboard", "metrics")


@router.get("/corridors")
async def corridors():
    return _live("AfricaDashboard", "corridors")


@router.get("/corridors/{corridor_id}")
async def corridor_detail(corridor_id: str):
    return _live("AfricaDashboard", "corridors/{corridor_id}", corridor_id=corridor_id)


@router.get("/countries")
async def countries():
    return _live("AfricaDashboard", "countries")


@router.get("/countries/{code}/status")
async def country_status(code: str):
    return _live("AfricaDashboard", "countries/{code}/status", code=code)


@router.get("/rails/status")
async def rails_status():
    return _live("AfricaDashboard", "rails/status")


@router.get("/sahara/status")
async def sahara_status():
    return _live("AfricaDashboard", "sahara/status")


@router.get("/commodity-nexus/status")
async def commodity_nexus_status():
    return _live("AfricaDashboard", "commodity-nexus/status")


@router.get("/aile/status")
async def aile_status():
    return _live("AfricaDashboard", "aile/status")


@router.get("/africa-token/status")
async def africa_token_status():
    return _live("AfricaDashboard", "africa-token/status")


@router.get("/reporting/regional")
async def reporting_regional():
    return _live("AfricaDashboard", "reporting/regional")
