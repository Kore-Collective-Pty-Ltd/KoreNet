"""
Treasury Hub Endpoints — v7.7.7

Covers:
  - api/treasury          TreasuryHubController  (sovereign treasury management)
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


_MODULE_DOMAIN = domain_from_module("treasury_hub_endpoints")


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
    """Fail-closed: no live treasury / nostro / transfer-approval backend is
    wired, so the hub refuses to fabricate a successful state change. Treasury
    transfers, approvals, rebalancing, LICK auth and GFO return 503 until a real
    backend is connected - no simulated success, no dual-approval bypass, no
    local fallback."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "treasury_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live treasury backend (nostro ledger + "
                "transfer-approval engine). This endpoint will not fabricate "
                "success (fail-closed)."
            ),
        },
    )


# ---------------------------------------------------------------------------
# Treasury Hub — api/treasury  (TreasuryHubController)
# ---------------------------------------------------------------------------
treasury_router = APIRouter(prefix="/api/treasury", tags=["Treasury Hub"])


@treasury_router.get("/health")
async def treasury_health():
    return live_health("TreasuryHub", "treasury-hub")


@treasury_router.get("/readiness")
async def treasury_readiness():
    return live_readiness("TreasuryHub", "treasury-hub")


@treasury_router.get("/status")
async def treasury_status():
    return _live("TreasuryHub", "status")


@treasury_router.get("/overview")
async def treasury_overview():
    return _live("TreasuryHub", "overview")


@treasury_router.get("/positions")
async def treasury_positions():
    return _live("TreasuryHub", "positions")


@treasury_router.get("/positions/{currency}")
async def treasury_position_by_currency(currency: str):
    return _live("TreasuryHub", "positions/{currency}", currency=currency)


@treasury_router.get("/nostro/accounts")
async def treasury_nostro_accounts():
    return _live("TreasuryHub", "nostro/accounts")


@treasury_router.get("/nostro/{bank_code}")
async def treasury_nostro_by_bank(bank_code: str):
    return _live("TreasuryHub", "nostro/{bank_code}", bank_code=bank_code)


@treasury_router.get("/fx/rates")
async def treasury_fx_rates():
    return _live("TreasuryHub", "fx/rates")


@treasury_router.get("/fx/rates/{pair}")
async def treasury_fx_rate_pair(pair: str):
    return _live("TreasuryHub", "fx/rates/{pair}", pair=pair)


@treasury_router.get("/liquidity")
async def treasury_liquidity():
    return _live("TreasuryHub", "liquidity")


@treasury_router.get("/cash-flow")
async def treasury_cash_flow():
    return _live("TreasuryHub", "cash-flow")


@treasury_router.post("/transfer/initiate")
async def treasury_transfer_initiate(body: SovereignPayload):
    return _live_post("TreasuryHub", "transfer/initiate", body=body)


@treasury_router.post("/transfer/approve/{ref}")
async def treasury_transfer_approve(ref: str, body: SovereignPayload):
    return _live_post("TreasuryHub", "transfer/approve/{ref}", body=body, ref=ref)


@treasury_router.post("/transfer/reject/{ref}")
async def treasury_transfer_reject(ref: str, body: SovereignPayload):
    return _live_post("TreasuryHub", "transfer/reject/{ref}", body=body, ref=ref)


@treasury_router.get("/transfers")
async def treasury_transfers():
    return _live("TreasuryHub", "transfers")


@treasury_router.get("/transfers/{ref}")
async def treasury_transfer(ref: str):
    return _live("TreasuryHub", "transfers/{ref}", ref=ref)


@treasury_router.get("/vault/master/balance")
async def treasury_vault_master_balance():
    return _live("TreasuryHub", "vault/master/balance")


@treasury_router.post("/rebalance")
async def treasury_rebalance(body: SovereignPayload):
    return _live_post("TreasuryHub", "rebalance", body=body)


@treasury_router.get("/reporting/summary")
async def treasury_reporting_summary():
    return _live("TreasuryHub", "reporting/summary")


@treasury_router.post("/lick/authenticate")
async def treasury_lick_authenticate(body: SovereignPayload):
    return _live_post("TreasuryHub", "lick/authenticate", body=body)


@treasury_router.post("/uv/visibility")
async def treasury_uv_visibility(body: SovereignPayload):
    return _live_post("TreasuryHub", "uv/visibility", body=body)


@treasury_router.post("/gfo/execute")
async def treasury_gfo_execute(body: SovereignPayload):
    return _live_post("TreasuryHub", "gfo/execute", body=body)


@treasury_router.post("/cross-integration/sync")
async def treasury_cross_integration_sync(body: SovereignPayload):
    return _live_post("TreasuryHub", "cross-integration/sync", body=body)


@treasury_router.post("/orchestrator/execute")
async def treasury_orchestrator_execute(body: SovereignPayload):
    return _live_post("TreasuryHub", "orchestrator/execute", body=body)


router = APIRouter()
router.include_router(treasury_router)
