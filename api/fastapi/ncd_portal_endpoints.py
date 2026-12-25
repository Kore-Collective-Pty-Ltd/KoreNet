"""
NCD Portal Endpoints — v7.7.7

Covers:
  - api/ncd   NCDController  (National Currency Deposit)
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


_MODULE_DOMAIN = domain_from_module("ncd_portal_endpoints")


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
    """Fail-closed (MACHINE LAW): no live NCD (National Currency Deposit) backend
    - deposit/withdrawal engine, approval workflow, certification issuer,
    GFO/LICK - is wired, so the portal refuses to fabricate a successful deposit,
    withdrawal, withdrawal approval, certification, LICK auth or GFO execution.
    A fabricated money-movement approval is the single most dangerous fake on
    this surface. These return 503 until a real backend is connected."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "ncd_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live NCD backend (deposit/withdrawal +"
                " approval workflow). This endpoint will not fabricate success"
                " (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/ncd", tags=["NCD Portal"])


@router.get("/health")
async def health():
    return live_health("NCD", "ncd-portal")


@router.get("/readiness")
async def readiness():
    return live_readiness("NCD", "ncd-portal")


@router.get("/status")
async def status():
    return _live("NCD", "status")


@router.get("/overview")
async def overview():
    return _live("NCD", "overview")


@router.get("/metrics")
async def metrics():
    return _live("NCD", "metrics")


@router.get("/currencies")
async def currencies():
    return _live("NCD", "currencies")


@router.get("/currencies/{currency}/balance")
async def currency_balance(currency: str):
    return _live("NCD", "currencies/{currency}/balance", currency=currency)


@router.get("/deposits")
async def deposits():
    return _live("NCD", "deposits")


@router.get("/deposits/{ref}")
async def deposit_detail(ref: str):
    return _live("NCD", "deposits/{ref}", ref=ref)


@router.post("/deposit/initiate")
async def deposit_initiate(body: SovereignPayload):
    return _live_post("NCD", "deposit/initiate", body=body)


@router.get("/withdrawals")
async def withdrawals():
    return _live("NCD", "withdrawals")


@router.get("/withdrawals/{ref}")
async def withdrawal_detail(ref: str):
    return _live("NCD", "withdrawals/{ref}", ref=ref)


@router.post("/withdrawal/initiate")
async def withdrawal_initiate(body: SovereignPayload):
    return _live_post("NCD", "withdrawal/initiate", body=body)


@router.post("/withdrawal/{ref}/approve")
async def withdrawal_approve(ref: str, body: SovereignPayload):
    return _live_post("NCD", "withdrawal/{ref}/approve", body=body, ref=ref)


@router.get("/corridors")
async def corridors():
    return _live("NCD", "corridors")


@router.get("/rails/status")
async def rails_status():
    return _live("NCD", "rails/status")


@router.get("/nostro/positions")
async def nostro_positions():
    return _live("NCD", "nostro/positions")


@router.get("/certifications")
async def certifications():
    return _live("NCD", "certifications")


@router.post("/certification/issue")
async def certification_issue(body: SovereignPayload):
    return _live_post("NCD", "certification/issue", body=body)


@router.get("/reporting/summary")
async def reporting_summary():
    return _live("NCD", "reporting/summary")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("NCD", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("NCD", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("NCD", "cross-integration/sync", body=body)
