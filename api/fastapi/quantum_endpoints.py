"""Quantum / KoreQuantum Dashboard Endpoints — v7.7.7"""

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


_MODULE_DOMAIN = domain_from_module("quantum_endpoints")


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
    """Fail-closed: no live KoreQuantum backend (PQC handshake engine + key
    rotation + QKD mesh) is wired, so the dashboard refuses to fabricate a
    successful handshake, key rotation, LICK auth or GFO execution. These return
    503 until a real backend is connected - no simulated success."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "quantum_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live KoreQuantum backend (PQC handshake "
                "engine). This endpoint will not fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/quantum", tags=["Quantum"])


@router.get("/health")
async def health():
    return live_health("KoreQuantum", "quantum")


@router.get("/readiness")
async def readiness():
    return live_readiness("KoreQuantum", "quantum")


@router.get("/status")
async def status():
    return _live("KoreQuantum", "status")


@router.get("/overview")
async def overview():
    return _live("KoreQuantum", "overview")


@router.get("/metrics")
async def metrics():
    return _live("KoreQuantum", "metrics")


@router.get("/handshake/status")
async def handshake_status():
    return _live("KoreQuantum", "handshake/status")


@router.get("/nodes")
async def nodes():
    return _live("KoreQuantum", "nodes")


@router.get("/nodes/{node_id}")
async def node_detail(node_id: str):
    return _live("KoreQuantum", "nodes/{node_id}", node_id=node_id)


@router.get("/keys/status")
async def keys_status():
    return _live("KoreQuantum", "keys/status")


@router.get("/satellite/mesh")
async def satellite_mesh():
    return _live("KoreQuantum", "satellite/mesh")


@router.get("/cqo/status")
async def cqo_status():
    return _live("KoreQuantum", "cqo/status")


@router.get("/architecture/summary")
async def architecture_summary():
    return _live("KoreQuantum", "architecture/summary")


@router.post("/handshake/initiate")
async def handshake_initiate(body: SovereignPayload):
    return _live_post("KoreQuantum", "handshake/initiate", body=body)


@router.post("/key/rotate")
async def key_rotate(body: SovereignPayload):
    return _live_post("KoreQuantum", "key/rotate", body=body)


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("KoreQuantum", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("KoreQuantum", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("KoreQuantum", "cross-integration/sync", body=body)
