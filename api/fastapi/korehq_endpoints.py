"""
KoreHQ Endpoints — v7.7.7

Covers:
  - api/korehq   KoreHQController  (Sovereign platform command nexus)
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


_MODULE_DOMAIN = domain_from_module("korehq_endpoints")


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
    """Fail-closed: no live KoreHQ command backend (fleet controller + sovereign
    stack health + GFO/LICK) is wired, so the command nexus refuses to fabricate
    a successful broadcast, mission update, LICK auth or GFO execution. These
    return 503 until a real backend is connected - no simulated success."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "korehq_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live KoreHQ command backend. This "
                "endpoint will not fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/korehq", tags=["KoreHQ"])


@router.get("/health")
async def health():
    return live_health("KoreHQ", "korehq")


@router.get("/readiness")
async def readiness():
    return live_readiness("KoreHQ", "korehq")


@router.get("/status")
async def status():
    return _live("KoreHQ", "status")


@router.get("/overview")
async def overview():
    return _live("KoreHQ", "overview")


@router.get("/metrics")
async def metrics():
    return _live("KoreHQ", "metrics")


@router.get("/mission/status")
async def mission_status():
    return _live("KoreHQ", "mission/status")


@router.get("/agents/fleet")
async def agents_fleet():
    return _live("KoreHQ", "agents/fleet")


@router.get("/agents/{agent_id}/status")
async def agent_status(agent_id: str):
    return _live("KoreHQ", "agents/{agent_id}/status", agent_id=agent_id)


@router.get("/sovereign/stack")
async def sovereign_stack():
    return _live("KoreHQ", "sovereign/stack")


@router.get("/one-korenet/status")
async def one_korenet_status():
    return _live("KoreHQ", "one-korenet/status")


@router.get("/celestial/cqo")
async def celestial_cqo():
    return _live("KoreHQ", "celestial/cqo")


@router.get("/quantum/handshake")
async def quantum_handshake():
    return _live("KoreHQ", "quantum/handshake")


@router.get("/global/corridors")
async def global_corridors():
    return _live("KoreHQ", "global/corridors")


@router.get("/reporting/executive")
async def reporting_executive():
    return _live("KoreHQ", "reporting/executive")


@router.post("/command/broadcast")
async def command_broadcast(body: SovereignPayload):
    return _live_post("KoreHQ", "command/broadcast", body=body)


@router.post("/mission/update")
async def mission_update(body: SovereignPayload):
    return _live_post("KoreHQ", "mission/update", body=body)


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("KoreHQ", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("KoreHQ", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("KoreHQ", "cross-integration/sync", body=body)
