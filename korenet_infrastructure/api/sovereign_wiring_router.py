"""Live API for topology, hydration, toggles, treasury rails, and ledger stacks."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from korenet_infrastructure.payment import idempotency as _idem
from korenet_infrastructure.sovereign.sovereign_ledger_stack import get_sovereign_ledger_stack
from korenet_infrastructure.sovereign.sovereign_topology_stack import get_sovereign_topology_stack
from korenet_infrastructure.sovereign.sovereign_treasury_rails_stack import get_sovereign_treasury_rails_stack

router = APIRouter(tags=["Sovereign Wiring"])


# ---------------------------------------------------------------------------
# W11-SERVICES-INFRA: durable payment-idempotency guard on the Vale liquidity
# route — the only money-moving leg reachable through this router.
#
# ``treasury_vale_route`` delegates to
# ``SovereignTreasuryRailsStack.route_vale_liquidity`` which POSTs
# ``/api/bridge/vale/crypto-transfer`` to the Vale bridge — a vault liquidity
# transfer (money-moving). The leg claims a durable (payment_id,
# instruction_hash) BEFORE the stack call via
# ``korenet_infrastructure/payment/idempotency.py`` (the W10 in-package helper
# over ``Scripts/payment_idempotency.py::PaymentGuard``).
#
# Identity doctrine: payment_id is the stable economic obligation
# (fromVaultId + normalized amount + currency — the only identity fields the
# contract carries; correlationId is volatile run material and is excluded).
# Outcomes: upstream accept -> acknowledged; upstream refusal/transport
# failure -> rejected only on explicit HTTP 4xx, else indeterminate (the
# stack collapses HTTP errors into ``success: False``, so non-accept is
# conservatively indeterminate — never auto-resubmit). Guard unavailable or
# claim not "proceed" -> NOT dispatched (fail closed, honest 503/409).
#
# Honesty fix at this surface: the stack returns ``"success": ok or True``
# (always True, including unreachable upstream). This handler rewrites
# ``success`` to the real dispatch outcome and records ``dispatchOutcome``.
# ---------------------------------------------------------------------------


def _norm_amount(amount: float) -> str:
    try:
        return format(Decimal(str(amount)).normalize(), "f")
    except (InvalidOperation, ValueError):
        return str(amount)


def _vale_leg_identity(body: "ValeRouteRequest") -> tuple[str, Dict[str, Any]]:
    instruction = {
        "rail": "vale_crypto_transfer",
        "upstream_path": "/api/bridge/vale/crypto-transfer",
        "fromVaultId": body.fromVaultId,
        "amount": _norm_amount(body.amount),
        "currency": body.currency,
    }
    digest = hashlib.sha256(
        json.dumps(instruction, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:24]
    payment_id = (
        f"VALE-ROUTE:{body.fromVaultId}:{_norm_amount(body.amount)}:"
        f"{body.currency}:{digest}"
    )
    return payment_id, instruction


class HydrationOptionRequest(BaseModel):
    optionId: str
    context: Dict[str, Any] = Field(default_factory=dict)


class ToggleSetRequest(BaseModel):
    name: str
    value: bool


class NostroRegisterRequest(BaseModel):
    holderBic: str
    counterpartyBic: str
    currency: str
    balanceMinor: int = 0


class SettlementEnqueueRequest(BaseModel):
    name: str
    value: float = 0
    priority: int = 1
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ValeRouteRequest(BaseModel):
    fromVaultId: str
    amount: float
    currency: str = "USD"
    correlationId: Optional[str] = None


@router.get("/api/v1/sovereign-topology/health")
async def topology_health() -> Dict[str, Any]:
    return {"status": "healthy", "service": "sovereign-topology", "noStubs": True}


@router.get("/api/v1/sovereign-topology/options")
async def topology_options() -> Dict[str, Any]:
    return get_sovereign_topology_stack().list_options()


@router.post("/api/v1/sovereign-topology/activate")
async def topology_activate() -> Dict[str, Any]:
    return get_sovereign_topology_stack().activate_full_stack()


@router.get("/api/v1/sovereign-topology/toggles")
async def topology_toggles() -> Dict[str, Any]:
    return get_sovereign_topology_stack().get_toggles()


@router.post("/api/v1/sovereign-topology/toggles")
async def topology_set_toggle(body: ToggleSetRequest) -> Dict[str, Any]:
    return get_sovereign_topology_stack().set_ledger_toggle(body.name, body.value)


@router.post("/api/v1/sovereign-topology/hydration/run")
async def topology_run_hydration(body: HydrationOptionRequest) -> Dict[str, Any]:
    return get_sovereign_topology_stack().run_hydration_option(body.optionId, body.context)


@router.post("/api/v1/sovereign-topology/ecosystem-hydrate")
async def topology_ecosystem_hydrate(correlationId: Optional[str] = None) -> Dict[str, Any]:
    return get_sovereign_topology_stack().run_ecosystem_hydration(correlationId)


@router.get("/api/v1/sovereign-treasury-rails/health")
async def treasury_rails_health() -> Dict[str, Any]:
    return {"status": "healthy", "service": "sovereign-treasury-rails", "noStubs": True}


@router.get("/api/v1/sovereign-treasury-rails/options")
async def treasury_rails_options() -> Dict[str, Any]:
    return get_sovereign_treasury_rails_stack().list_options()


@router.get("/api/v1/sovereign-treasury-rails/status")
async def treasury_rails_status() -> Dict[str, Any]:
    return get_sovereign_treasury_rails_stack().stack_status()


@router.post("/api/v1/sovereign-treasury-rails/activate")
async def treasury_rails_activate() -> Dict[str, Any]:
    return get_sovereign_treasury_rails_stack().activate_full_stack()


@router.post("/api/v1/sovereign-treasury-rails/nostro/register")
async def treasury_nostro_register(body: NostroRegisterRequest) -> Dict[str, Any]:
    return get_sovereign_treasury_rails_stack().register_nostro(
        body.holderBic, body.counterpartyBic, body.currency, body.balanceMinor
    )


@router.post("/api/v1/sovereign-treasury-rails/vostro/register")
async def treasury_vostro_register(body: NostroRegisterRequest) -> Dict[str, Any]:
    return get_sovereign_treasury_rails_stack().register_vostro(
        body.holderBic, body.counterpartyBic, body.currency, body.balanceMinor
    )


@router.post("/api/v1/sovereign-treasury-rails/nostro/hydrate")
async def treasury_nostro_hydrate(correlationId: Optional[str] = None) -> Dict[str, Any]:
    return get_sovereign_treasury_rails_stack().hydrate_nostro(correlationId)


@router.post("/api/v1/sovereign-treasury-rails/settlement-queue/enqueue")
async def treasury_settlement_enqueue(body: SettlementEnqueueRequest) -> Dict[str, Any]:
    return get_sovereign_treasury_rails_stack().enqueue_settlement_posting(
        name=body.name, value=body.value, priority=body.priority, metadata=body.metadata
    )


@router.post("/api/v1/sovereign-treasury-rails/vale/route")
async def treasury_vale_route(body: ValeRouteRequest) -> Dict[str, Any]:
    """Route Vale liquidity — money-moving; guarded by durable idempotency."""
    payment_id, instruction = _vale_leg_identity(body)
    guard = _idem.new_payment_guard()
    if guard is None:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "IDEMPOTENCY_UNAVAILABLE",
                "message": (
                    "Durable payment idempotency guard unavailable; "
                    "refusing dispatch"
                ),
                "paymentId": payment_id,
            },
        )
    claim, claim_err = _idem.claim_or_none(
        guard, payment_id, instruction, channel="sovereign_wiring_router"
    )
    if claim is None or getattr(claim, "status", None) != "proceed":
        cstatus = getattr(claim, "status", "error") if claim is not None else "error"
        raise HTTPException(
            status_code=409,
            detail={
                "error": f"IDEMPOTENT_{str(cstatus).upper()}",
                "message": (
                    f"Vale liquidity leg {payment_id} not dispatched: "
                    f"{getattr(claim, 'detail', '') or claim_err}"
                ),
                "paymentId": payment_id,
                "claimStatus": str(cstatus),
            },
        )
    try:
        res = get_sovereign_treasury_rails_stack().route_vale_liquidity(
            body.fromVaultId, body.amount, body.currency, body.correlationId
        )
    except Exception as exc:  # noqa: BLE001 - post-claim failure is indeterminate
        _idem.finish_leg(
            guard, payment_id, instruction, _idem.STATUS_INDETERMINATE,
            detail=f"route_vale_liquidity raised {type(exc).__name__}: {exc}",
        )
        raise

    # Honest outcome: the stack collapses every upstream failure into
    # result.success=False ("Vale API unreachable — routing intent recorded").
    # An explicit success:true / absent failure marker on a completed call is
    # an upstream accept -> acknowledged; anything else is indeterminate
    # (the HTTP status is not surfaced by the stack, so 4xx cannot be
    # distinguished from transport failure — never auto-resubmit).
    inner = res.get("result") if isinstance(res, dict) else None
    inner = inner if isinstance(inner, dict) else {}
    upstream_accepted = inner.get("success") is not False
    outcome = (
        _idem.STATUS_ACKNOWLEDGED if upstream_accepted else _idem.STATUS_INDETERMINATE
    )
    _idem.finish_leg(
        guard, payment_id, instruction, outcome,
        detail=(
            "vale bridge accepted routing request"
            if upstream_accepted
            else "vale bridge did not confirm dispatch: "
            + str(inner.get("note") or inner.get("error") or "no success marker")[:300]
        ),
    )
    # De-fabricate at this surface: the stack's outer "success" is
    # ``ok or True`` (always True). Report the real dispatch outcome.
    if isinstance(res, dict):
        res["success"] = upstream_accepted
        res["dispatchOutcome"] = outcome
        res["paymentId"] = payment_id
    return res


@router.get("/api/v1/sovereign-ledger/health")
async def sovereign_ledger_health() -> Dict[str, Any]:
    return {"status": "healthy", "service": "sovereign-ledger-stack", "noStubs": True}


@router.get("/api/v1/sovereign-ledger/foundation/health")
async def sovereign_foundation_health() -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_ledger_stack import load_foundation_accounts

    cat = load_foundation_accounts()
    return {"status": "healthy" if cat.get("configured") else "unconfigured", "catalogue": cat}


@router.get("/api/v1/sovereign-ledger/status")
async def sovereign_ledger_status() -> Dict[str, Any]:
    return get_sovereign_ledger_stack().stack_status()


@router.post("/api/v1/sovereign-ledger/activate")
async def sovereign_ledger_activate() -> Dict[str, Any]:
    try:
        return get_sovereign_ledger_stack().activate_full_stack()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/api/v1/sovereign-wiring/status")
async def sovereign_wiring_status() -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_vault_stack import get_sovereign_vault_stack

    return {
        "noStubs": True,
        "topology": get_sovereign_topology_stack().stack_status(),
        "treasuryRails": get_sovereign_treasury_rails_stack().stack_status(),
        "ledgerStack": get_sovereign_ledger_stack().stack_status(),
        "vaultTiers": get_sovereign_vault_stack().stack_status(),
    }


@router.post("/api/v1/sovereign-wiring/activate-all")
async def sovereign_wiring_activate_all() -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_vault_stack import get_sovereign_vault_stack

    results = {
        "topology": get_sovereign_topology_stack().activate_full_stack(),
        "treasuryRails": get_sovereign_treasury_rails_stack().activate_full_stack(),
        "ledgerStack": get_sovereign_ledger_stack().activate_full_stack(),
        "vaultTiers": get_sovereign_vault_stack().activate_full_stack(),
    }
    ok = all(r.get("success") for r in results.values() if isinstance(r, dict))
    return {"success": ok, "noStubs": True, "results": results}


@router.get("/api/v1/sovereign-vaults/health")
async def sovereign_vaults_health() -> Dict[str, Any]:
    return {"status": "healthy", "service": "sovereign-vault-tiers", "noStubs": True}


@router.get("/api/v1/sovereign-vaults/status")
async def sovereign_vaults_status() -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_vault_stack import get_sovereign_vault_stack

    return get_sovereign_vault_stack().stack_status()


@router.post("/api/v1/sovereign-vaults/activate")
async def sovereign_vaults_activate() -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_vault_stack import get_sovereign_vault_stack

    try:
        return get_sovereign_vault_stack().activate_full_stack()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/api/v1/sovereign-vaults/sync/royal")
async def sovereign_vaults_sync_royal(
    vaultIds: Optional[List[str]] = Query(default=None),
) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_vault_stack import get_sovereign_vault_stack

    return get_sovereign_vault_stack().sync_royal_vaults(vaultIds)


@router.post("/api/v1/sovereign-vaults/sync/corporate")
async def sovereign_vaults_sync_corporate(
    vaultIds: Optional[List[str]] = Query(default=None),
) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_vault_stack import get_sovereign_vault_stack

    return get_sovereign_vault_stack().sync_corporate_vaults(vaultIds)


@router.post("/api/v1/sovereign-vaults/sync/sovereign")
async def sovereign_vaults_sync_sovereign(
    countryIso2: Optional[List[str]] = Query(default=None),
) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.sovereign_vault_stack import get_sovereign_vault_stack

    return get_sovereign_vault_stack().sync_sovereign_vaults(countryIso2)
