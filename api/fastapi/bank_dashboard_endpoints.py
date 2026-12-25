"""
Bank Dashboard Endpoints — v7.7.7

Covers:
  - api/bank-dashboard   BankDashboardController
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


_MODULE_DOMAIN = domain_from_module("bank_dashboard_endpoints")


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
    """Fail-closed: this dashboard has no wired backend, so it refuses to
    fabricate a successful state change. State-change POST operations return 503
    until a real backend is connected - no fabricated success, no local fallback."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "dashboard_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live backend. This endpoint will not "
                "fabricate success (fail-closed)."
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/bank-dashboard", tags=["Bank Dashboard"])


@router.get("/health")
async def health():
    return live_health("BankDashboard", "bank_dashboard_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("BankDashboard", "bank_dashboard_endpoints")


@router.get("/status")
async def status():
    return _live("BankDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("BankDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("BankDashboard", "metrics")


@router.get("/banks")
async def banks():
    return _live("BankDashboard", "banks")


@router.get("/banks/{bank_code}")
async def bank_detail(bank_code: str):
    return _live("BankDashboard", "banks/{bank_code}", bank_code=bank_code)


@router.get("/correspondents")
async def correspondents():
    return _live("BankDashboard", "correspondents")


@router.get("/onboarding/queue")
async def onboarding_queue():
    return _live("BankDashboard", "onboarding/queue")


@router.get("/connectivity/status")
async def connectivity_status():
    return _live("BankDashboard", "connectivity/status")


@router.get("/nostro/coverage")
async def nostro_coverage():
    return _live("BankDashboard", "nostro/coverage")


@router.get("/transactions/recent")
async def transactions_recent():
    return _live("BankDashboard", "transactions/recent")


@router.post("/bank/onboard")
async def bank_onboard(body: SovereignPayload):
    return _live_post("BankDashboard", "bank/onboard", body=body)


@router.post("/bank/{bank_code}/suspend")
async def bank_suspend(bank_code: str, body: SovereignPayload):
    return _live_post(
        "BankDashboard", "bank/{bank_code}/suspend", body=body, bank_code=bank_code
    )


@router.post("/bank/{bank_code}/activate")
async def bank_activate(bank_code: str, body: SovereignPayload):
    return _live_post(
        "BankDashboard", "bank/{bank_code}/activate", body=body, bank_code=bank_code
    )


@router.get("/reporting/summary")
async def reporting_summary():
    return _live("BankDashboard", "reporting/summary")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("BankDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("BankDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("BankDashboard", "cross-integration/sync", body=body)
