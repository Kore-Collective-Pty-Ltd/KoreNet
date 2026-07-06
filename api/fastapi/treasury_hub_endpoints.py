"""
Treasury Hub Endpoints — v7.7.7

Covers:
  - api/treasury          TreasuryHubController  (sovereign treasury management)
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

VERSION = "7.7.7"


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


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
    return _ok(service="TreasuryHub", state="LIVE")


@treasury_router.get("/readiness")
async def treasury_readiness():
    return {"ready": True, "service": "TreasuryHub"}


@treasury_router.get("/status")
async def treasury_status():
    # No treasury backend is wired: do not assert master-vault online / adequate
    # liquidity (fabricated health). Report honest unknown/false.
    return _ok(
        service="TreasuryHub",
        vaultsMasterOnline=False,
        nostroAccountsActive=0,
        openTransfers=0,
        liquidityState="UNKNOWN",
    )


@treasury_router.get("/overview")
async def treasury_overview():
    return _ok(
        service="TreasuryHub",
        totalAUM=0,
        currency="USD",
        cashPosition=0,
        investedPosition=0,
        pendingSettlement=0,
    )


@treasury_router.get("/positions")
async def treasury_positions():
    return _ok(service="TreasuryHub", positions=[], currencyCount=0)


@treasury_router.get("/positions/{currency}")
async def treasury_position_by_currency(currency: str):
    return _ok(
        currency=currency.upper(),
        balance=0,
        available=0,
        reserved=0,
        service="TreasuryHub",
    )


@treasury_router.get("/nostro/accounts")
async def treasury_nostro_accounts():
    return _ok(service="TreasuryHub", nostroAccounts=[], totalAccounts=0)


@treasury_router.get("/nostro/{bank_code}")
async def treasury_nostro_by_bank(bank_code: str):
    return _ok(
        bankCode=bank_code.upper(),
        accountNumber=None,
        balance=0,
        currency="USD",
        lastReconciled=datetime.now(timezone.utc).date().isoformat(),
        service="TreasuryHub",
    )


@treasury_router.get("/fx/rates")
async def treasury_fx_rates():
    return _ok(
        service="TreasuryHub", rates={}, baseCurrency="USD", rateSource="KoreOracle"
    )


@treasury_router.get("/fx/rates/{pair}")
async def treasury_fx_rate_pair(pair: str):
    return _ok(
        pair=pair.upper(),
        rate=0.0,
        bid=0.0,
        ask=0.0,
        source="KoreOracle",
        service="TreasuryHub",
    )


@treasury_router.get("/liquidity")
async def treasury_liquidity():
    # No liquidity/stress-test engine is wired: do not assert an ADEQUATE state,
    # full cushion or a PASS stress test (fabricated assurances).
    return _ok(
        service="TreasuryHub",
        liquidityRatio=0.0,
        state="UNKNOWN",
        cushionPercent=0.0,
        stressTestStatus="UNKNOWN",
    )


@treasury_router.get("/cash-flow")
async def treasury_cash_flow():
    return _ok(
        service="TreasuryHub",
        inflowToday=0,
        outflowToday=0,
        netToday=0,
        forecastTomorrow=0,
        currency="USD",
    )


@treasury_router.post("/transfer/initiate")
async def treasury_transfer_initiate(body: SovereignPayload):
    sqga_audit("TreasuryHub", "transfer.initiate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("transfer.initiate")


@treasury_router.post("/transfer/approve/{ref}")
async def treasury_transfer_approve(ref: str, body: SovereignPayload):
    _backend_required(f"transfer.approve:{ref}")


@treasury_router.post("/transfer/reject/{ref}")
async def treasury_transfer_reject(ref: str, body: SovereignPayload):
    _backend_required(f"transfer.reject:{ref}")


@treasury_router.get("/transfers")
async def treasury_transfers():
    return _ok(service="TreasuryHub", transfers=[], total=0, pendingCount=0)


@treasury_router.get("/transfers/{ref}")
async def treasury_transfer(ref: str):
    # No transfer store is wired: do not assert COMPLETED (fabricated finality).
    return _ok(transferRef=ref, status="UNKNOWN", service="TreasuryHub")


@treasury_router.get("/vault/master/balance")
async def treasury_vault_master_balance():
    return _ok(
        service="TreasuryHub",
        vaultId="MASTER",
        balance=0,
        currency="USD",
        locked=0,
        available=0,
    )


@treasury_router.post("/rebalance")
async def treasury_rebalance(body: SovereignPayload):
    sqga_audit("TreasuryHub", "rebalance", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("rebalance")


@treasury_router.get("/reporting/summary")
async def treasury_reporting_summary():
    return _ok(
        service="TreasuryHub",
        period=datetime.now(timezone.utc).date().isoformat(),
        totalTransfers=0,
        totalVolume=0,
        currency="USD",
        nostroReconciled=False,
    )


@treasury_router.post("/lick/authenticate")
async def treasury_lick_authenticate(body: SovereignPayload):
    sqga_audit("TreasuryHub", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@treasury_router.post("/uv/visibility")
async def treasury_uv_visibility(body: SovereignPayload):
    sqga_audit("TreasuryHub", "uv.visibility", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("uv.visibility")


@treasury_router.post("/gfo/execute")
async def treasury_gfo_execute(body: SovereignPayload):
    sqga_audit("TreasuryHub", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@treasury_router.post("/cross-integration/sync")
async def treasury_cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "TreasuryHub", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")


@treasury_router.post("/orchestrator/execute")
async def treasury_orchestrator_execute(body: SovereignPayload):
    sqga_audit("TreasuryHub", "orchestrator.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("orchestrator.execute")


# ---------------------------------------------------------------------------
# Combined router exported for main.py
# ---------------------------------------------------------------------------
from sqga_audit import sqga_audit

router = APIRouter()
router.include_router(treasury_router)
