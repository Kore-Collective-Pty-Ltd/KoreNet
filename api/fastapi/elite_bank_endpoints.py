"""
Elite Bank Endpoints — v7.7.7

Covers:
  - api/elite-bank   EliteBankController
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


_MODULE_DOMAIN = domain_from_module("elite_bank_endpoints")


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
    """Fail-closed: no live Elite Bank core / FX / transfer-approval / compliance
    backend is wired, so the dashboard refuses to fabricate a successful state
    change. Account opening, FX exchange, transfers, approvals, LICK auth and GFO
    return 503 until a real backend is connected - no simulated success, no
    dual-approval bypass, no local fallback."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "elite_bank_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live Elite Bank backend (core ledger + "
                "FX + approval + compliance engine). This endpoint will not "
                "fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/elite-bank", tags=["Elite Bank"])


@router.get("/health")
async def health():
    return live_health("EliteBank", "elite_bank_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("EliteBank", "elite_bank_endpoints")


@router.get("/status")
async def status():
    return _live("EliteBank", "status")


@router.get("/overview")
async def overview():
    return _live("EliteBank", "overview")


@router.get("/metrics")
async def metrics():
    return _live("EliteBank", "metrics")


@router.get("/accounts")
async def accounts():
    return _live("EliteBank", "accounts")


@router.get("/accounts/{account_id}")
async def account_detail(account_id: str):
    return _live("EliteBank", "accounts/{account_id}", account_id=account_id)


@router.post("/accounts/open")
async def account_open(body: SovereignPayload):
    return _live_post("EliteBank", "accounts/open", body=body)


@router.get("/treasury/positions")
async def treasury_positions():
    return _live("EliteBank", "treasury/positions")


@router.get("/private-wealth/clients")
async def private_wealth_clients():
    return _live("EliteBank", "private-wealth/clients")


@router.get("/private-wealth/portfolios")
async def private_wealth_portfolios():
    return _live("EliteBank", "private-wealth/portfolios")


@router.get("/fx/rates")
async def fx_rates():
    return _live("EliteBank", "fx/rates")


@router.post("/fx/exchange")
async def fx_exchange(body: SovereignPayload):
    return _live_post("EliteBank", "fx/exchange", body=body)


@router.get("/transfers")
async def transfers():
    return _live("EliteBank", "transfers")


@router.post("/transfer/initiate")
async def transfer_initiate(body: SovereignPayload):
    return _live_post("EliteBank", "transfer/initiate", body=body)


@router.post("/transfer/{ref}/approve")
async def transfer_approve(ref: str, body: SovereignPayload):
    return _live_post("EliteBank", "transfer/{ref}/approve", body=body, ref=ref)


@router.get("/vaults/sovereign")
async def vaults_sovereign():
    return _live("EliteBank", "vaults/sovereign")


@router.get("/bonds")
async def bonds():
    return _live("EliteBank", "bonds")


@router.get("/lending/positions")
async def lending_positions():
    return _live("EliteBank", "lending/positions")


@router.get("/compliance/status")
async def compliance_status():
    return _live("EliteBank", "compliance/status")


@router.get("/reporting/statement")
async def reporting_statement():
    return _live("EliteBank", "reporting/statement")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("EliteBank", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("EliteBank", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("EliteBank", "cross-integration/sync", body=body)
