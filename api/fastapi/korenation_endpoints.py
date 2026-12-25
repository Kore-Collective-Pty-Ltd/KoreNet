"""KoreNation Dashboard Endpoints — v7.7.7"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, status
from korenet_infrastructure.api.dashboard_live import (domain_from_module,
                                                       live_action_ok,
                                                       live_health, live_ok,
                                                       live_readiness)
from pydantic import BaseModel
from sqga_audit import GENESIS_ROOT, sqga_audit, sqga_signing_active

VERSION = "7.7.7"


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


_MODULE_DOMAIN = domain_from_module("korenation_endpoints")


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


def _backend_required(operation: str) -> Dict[str, Any]:
    # FAIL-CLOSED (MACHINE LAW): no backend wired; refuse to fabricate success.
    # NB: use the literal 503 because the fastapi `status` import is shadowed by
    # the module-level `status()` route below.
    raise HTTPException(
        status_code=503,
        detail={
            "error": "korenation_backend_not_wired",
            "operation": operation,
            "message": "This operation cannot be performed: no backend is connected.",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


# --------------------------------------------------------------------------- SQGA
# Sovereign Quantum Global Audit (SQGA): every authoritative KoreNation action is
# written to the shared SQGA plane (LICK-signed intent envelope + canonical SHA-256,
# GENESIS-07 root, NEXUS Quantum Sovereign Mesh Fabric) BEFORE it is treated as
# authoritative. Delegates to the shared emitter (api/fastapi/sqga_audit.py) so the
# whole fleet shares one implementation, including the opt-in KoreChain anchor path.
def _sqga_audit(
    operation: str, body: Optional[BaseModel], gate_outcome: str
) -> Dict[str, Any]:
    """Record an authoritative KoreNation action to SQGA (fail-closed; never raises)."""
    try:
        params = body.model_dump() if body is not None else None
    except Exception:  # noqa: BLE001 - never let param extraction break the record
        params = None
    return sqga_audit("KoreNation", operation, params, gate_outcome)


router = APIRouter(prefix="/api/korenation", tags=["KoreNation"])


@router.get("/health")
async def health():
    return live_health("KoreNation", "korenation")


@router.get("/readiness")
async def readiness():
    return live_readiness("KoreNation", "korenation")


@router.get("/status")
async def status():
    return _live("KoreNation", "status")


@router.get("/overview")
async def overview():
    return _live("KoreNation", "overview")


@router.get("/metrics")
async def metrics():
    return _live("KoreNation", "metrics")


@router.get("/jurisdictions")
async def jurisdictions():
    return _live("KoreNation", "jurisdictions")


@router.get("/jurisdictions/{code}")
async def jurisdiction_detail(code: str):
    return _live("KoreNation", "jurisdictions/{code}", code=code)


@router.get("/citizens")
async def citizens():
    return _live("KoreNation", "citizens")


@router.get("/citizens/{citizen_id}")
async def citizen_detail(citizen_id: str):
    return _live("KoreNation", "citizens/{citizen_id}", citizen_id=citizen_id)


@router.get("/services")
async def services():
    return _live("KoreNation", "services")


@router.get("/services/{service_id}/status")
async def service_status(service_id: str):
    return _live("KoreNation", "services/{service_id}/status", service_id=service_id)


@router.get("/global-passport/status")
async def global_passport_status():
    return _live("KoreNation", "global-passport/status")


@router.get("/sovereignty/score")
async def sovereignty_score():
    return _live("KoreNation", "sovereignty/score")


@router.post("/citizen/register")
async def citizen_register(body: SovereignPayload):
    return _live_post("KoreNation", "citizen/register", body=body)


@router.post("/jurisdiction/activate")
async def jurisdiction_activate(body: SovereignPayload):
    return _live_post("KoreNation", "jurisdiction/activate", body=body)


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("KoreNation", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("KoreNation", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("KoreNation", "cross-integration/sync", body=body)
