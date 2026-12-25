"""
Vault Dashboard Endpoints — v7.7.7

Covers:
  - api/vault-dashboard   VaultDashboardController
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


_MODULE_DOMAIN = domain_from_module("vault_dashboard_endpoints")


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

router = APIRouter(prefix="/api/vault-dashboard", tags=["Vault Dashboard"])


@router.get("/health")
async def health():
    return live_health("VaultDashboard", "vault-dashboard")


@router.get("/readiness")
async def readiness():
    return live_readiness("VaultDashboard", "vault-dashboard")


@router.get("/status")
async def status():
    return _live("VaultDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("VaultDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("VaultDashboard", "metrics")


@router.get("/vaults")
async def vaults():
    return _live("VaultDashboard", "vaults")


@router.get("/vaults/{vault_id}")
async def vault_detail(vault_id: str):
    return _live("VaultDashboard", "vaults/{vault_id}", vault_id=vault_id)


@router.get("/balances")
async def balances():
    return _live("VaultDashboard", "balances")


@router.get("/balances/{currency}")
async def balance_by_currency(currency: str):
    return _live("VaultDashboard", "balances/{currency}", currency=currency)


@router.get("/nostro/accounts")
async def nostro_accounts():
    return _live("VaultDashboard", "nostro/accounts")


@router.get("/master/balance")
async def master_balance():
    return _live("VaultDashboard", "master/balance")


@router.get("/alerts")
async def alerts():
    return _live("VaultDashboard", "alerts")


@router.get("/dao/proposals")
async def dao_proposals():
    return _live("VaultDashboard", "dao/proposals")


@router.post("/vault/lock/{vault_id}")
async def lock_vault(vault_id: str, body: SovereignPayload):
    return _live_post(
        "VaultDashboard", "vault/lock/{vault_id}", body=body, vault_id=vault_id
    )


@router.post("/vault/unlock/{vault_id}")
async def unlock_vault(vault_id: str, body: SovereignPayload):
    return _live_post(
        "VaultDashboard", "vault/unlock/{vault_id}", body=body, vault_id=vault_id
    )


@router.post("/rebalance")
async def rebalance(body: SovereignPayload):
    return _live_post("VaultDashboard", "rebalance", body=body)


@router.get("/reporting/snapshot")
async def reporting_snapshot():
    return _live("VaultDashboard", "reporting/snapshot")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("VaultDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("VaultDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("VaultDashboard", "cross-integration/sync", body=body)
