"""LICK Dashboard Endpoints — v7.7.7"""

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


_MODULE_DOMAIN = domain_from_module("lick_dashboard_endpoints")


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
    """Fail-closed: this dashboard has no wired LICK sovereign-ledger backend, so
    it refuses to fabricate a successful registration / verification / execution.
    State-change and verification operations return 503 until a real LICK signing
    + verification service is connected - there is no fabricated success (e.g.
    hardcoded verified=True / lickVerified=True / sigId) and no local fallback."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "lick_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live LICK sovereign-ledger backend "
                "(HMAC signing + signature verification + registry). This "
                "endpoint will not fabricate success (fail-closed)."
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/lick-dashboard", tags=["LICK Dashboard"])


@router.get("/health")
async def health():
    return live_health("LICKDashboard", "lick-dashboard")


@router.get("/readiness")
async def readiness():
    return live_readiness("LICKDashboard", "lick-dashboard")


@router.get("/status")
async def status():
    return _live("LICKDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("LICKDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("LICKDashboard", "metrics")


@router.get("/signatures/recent")
async def signatures_recent():
    return _live("LICKDashboard", "signatures/recent")


@router.get("/signatures/{sig_id}")
async def signature_detail(sig_id: str):
    return _live("LICKDashboard", "signatures/{sig_id}", sig_id=sig_id)


@router.get("/registries")
async def registries():
    return _live("LICKDashboard", "registries")


@router.get("/registries/{registry_id}")
async def registry_detail(registry_id: str):
    return _live("LICKDashboard", "registries/{registry_id}", registry_id=registry_id)


@router.get("/entities")
async def entities():
    return _live("LICKDashboard", "entities")


@router.get("/chain/status")
async def chain_status():
    return _live("LICKDashboard", "chain/status")


@router.get("/cli/status")
async def cli_status():
    return _live("LICKDashboard", "cli/status")


@router.get("/sovereign/manifest")
async def sovereign_manifest():
    return _live("LICKDashboard", "sovereign/manifest")


@router.post("/entity/register")
async def entity_register(body: SovereignPayload):
    return _live_post("LICKDashboard", "entity/register", body=body)


@router.post("/signature/verify")
async def signature_verify(body: SovereignPayload):
    return _live_post("LICKDashboard", "signature/verify", body=body)


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("LICKDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("LICKDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("LICKDashboard", "cross-integration/sync", body=body)
