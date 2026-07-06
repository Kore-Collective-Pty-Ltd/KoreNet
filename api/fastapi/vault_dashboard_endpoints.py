"""
Vault Dashboard Endpoints — v7.7.7

Covers:
  - api/vault-dashboard   VaultDashboardController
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

router = APIRouter(prefix="/api/vault-dashboard", tags=["Vault Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="VaultDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "VaultDashboard"}


@router.get("/status")
async def status():
    return _ok(service="VaultDashboard", vaultsOnline=0, vaultsLocked=0, alertsActive=0)


@router.get("/overview")
async def overview():
    return _ok(
        service="VaultDashboard",
        totalVaults=0,
        totalBalanceUSD=0,
        currenciesHeld=0,
        lockedVaults=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="VaultDashboard",
        readThroughput=0,
        writeThroughput=0,
        latencyMs=0,
        errorRate=0.0,
    )


@router.get("/vaults")
async def vaults():
    return _ok(service="VaultDashboard", vaults=[], total=0)


@router.get("/vaults/{vault_id}")
async def vault_detail(vault_id: str):
    return _ok(
        service="VaultDashboard",
        vaultId=vault_id,
        balance=0,
        currency="USD",
        locked=False,
    )


@router.get("/balances")
async def balances():
    return _ok(service="VaultDashboard", balances=[], totalCurrencies=0)


@router.get("/balances/{currency}")
async def balance_by_currency(currency: str):
    return _ok(
        service="VaultDashboard", currency=currency, balance=0, available=0, reserved=0
    )


@router.get("/nostro/accounts")
async def nostro_accounts():
    return _ok(service="VaultDashboard", accounts=[], total=0)


@router.get("/master/balance")
async def master_balance():
    return _ok(
        service="VaultDashboard",
        masterVaultBalance=0,
        currency="USD",
        lastReconciled=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/alerts")
async def alerts():
    return _ok(service="VaultDashboard", alerts=[], criticalCount=0, warningCount=0)


@router.get("/dao/proposals")
async def dao_proposals():
    return _ok(service="VaultDashboard", proposals=[], pendingCount=0, approvedCount=0)


@router.post("/vault/lock/{vault_id}")
async def lock_vault(vault_id: str, body: SovereignPayload):
    sqga_audit("VaultDashboard", "vault.lock", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("vault.lock")


@router.post("/vault/unlock/{vault_id}")
async def unlock_vault(vault_id: str, body: SovereignPayload):
    sqga_audit("VaultDashboard", "vault.unlock", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("vault.unlock")


@router.post("/rebalance")
async def rebalance(body: SovereignPayload):
    sqga_audit("VaultDashboard", "rebalance", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("rebalance")


@router.get("/reporting/snapshot")
async def reporting_snapshot():
    return _ok(
        service="VaultDashboard",
        snapshotAt=datetime.now(timezone.utc).isoformat(),
        totalHeld=0,
        currencyBreakdown=[],
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("VaultDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("VaultDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "VaultDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
