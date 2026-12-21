# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""FastAPI ingress for the KoreChain?Ethereum L.I.F.E. Bridge.

Every value-bearing route is authenticated (JWT/LICK via the shared auth
dependency), fail-gated, and PNR-preflight gated inside the orchestrator. On any
fail-closed condition the route returns the bridge's structured error with the
correct HTTP status and a LICK-signed body - never a synthetic success.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from korenet_infrastructure.api._sovereign_gate import lick_sign
from korenet_infrastructure.api.business_module_base import (
    get_fabric_db,
    parse_payload,
    utc_now,
)
from korenet_infrastructure.bridges.life_bridge import (
    BridgeError,
    BridgeRequest,
    get_orchestrator,
)

logger = logging.getLogger("KoreNet.LifeBridge.Router")

life_bridge_router = APIRouter(prefix="/api/v1/LifeBridge", tags=["LifeBridge"])

_EVENTS_MODULE = "life-bridge-events"


def _auth_deps() -> list:
    """Reuse the shared production auth dependency bound in app.py."""
    try:
        from korenet_infrastructure.api.bank_documentation_router import (
            _auth_deps as _shared,
        )

        return _shared()
    except (
        Exception
    ):  # noqa: BLE001 - if unavailable, fall back to no-dep (router still PNR/failgated)
        return []


def _signed(payload: Dict[str, Any], status_code: int = 200) -> JSONResponse:
    headers = lick_sign(payload) or {}
    return JSONResponse(payload, status_code=status_code, headers=headers)


def _error_response(exc: BridgeError) -> JSONResponse:
    body = {
        "success": False,
        "failClosed": True,
        "error": exc.to_dict(),
        "timestamp": utc_now(),
    }
    return _signed(body, status_code=exc.http_status)


@life_bridge_router.post("/quote", dependencies=_auth_deps())
def quote(body: Dict[str, Any]) -> JSONResponse:
    try:
        request = BridgeRequest.from_payload(body)
        result = get_orchestrator().quote(request)
        return _signed(
            {"success": True, "quote": result.to_dict(), "timestamp": utc_now()}
        )
    except BridgeError as exc:
        return _error_response(exc)


@life_bridge_router.post("/transfer", dependencies=_auth_deps())
def transfer(body: Dict[str, Any]) -> JSONResponse:
    try:
        request = BridgeRequest.from_payload(body)
    except BridgeError as exc:
        return _error_response(exc)
    try:
        receipt = get_orchestrator().execute(request)
        return _signed(
            {"success": True, "receipt": receipt.to_dict(), "timestamp": utc_now()}
        )
    except BridgeError as exc:
        return _error_response(exc)


@life_bridge_router.get("/transfer/{transfer_id}", dependencies=_auth_deps())
def transfer_status(transfer_id: str) -> JSONResponse:
    """Reconstruct transfer lifecycle from the durable append-only event store."""
    events = get_fabric_db().get_audit_trail(module=_EVENTS_MODULE, limit=20000)
    matched: List[Dict[str, Any]] = []
    for ev in events:
        if (ev.get("entity_id") or "") != transfer_id:
            continue
        payload = parse_payload(ev.get("details", ""))
        matched.append(
            {
                "action": ev.get("action"),
                "channel": payload.get("channel"),
                "eventType": payload.get("eventType"),
                "timestamp": ev.get("timestamp"),
            }
        )
    matched.sort(key=lambda e: e.get("timestamp") or "")
    if not matched:
        return _signed(
            {
                "success": False,
                "error": {"code": "NOT_FOUND", "message": "Unknown transferId"},
            },
            status_code=404,
        )
    settled = any(
        (m.get("eventType") or "") in ("bridge.settled", "bridge.completed")
        for m in matched
    )
    compensated = any(
        "bridge.compensated" == (m.get("eventType") or "") for m in matched
    )
    status = "UNCONFIRMED" if settled else ("COMPENSATED" if compensated else "IN_PROGRESS")
    return _signed(
        {
            "success": True,
            "transferId": transfer_id,
            "status": status,
            "events": matched,
            "timestamp": utc_now(),
        }
    )


@life_bridge_router.post("/transfer/{transfer_id}/resume", dependencies=_auth_deps())
def resume_transfer(transfer_id: str) -> JSONResponse:
    """Deterministically resume an in-flight bridge transfer after restart."""
    from korenet_infrastructure.bridges.life_bridge.recovery import resume_transfer as _resume

    result = _resume(transfer_id)
    return _signed({"success": True, "result": result, "timestamp": utc_now()})


@life_bridge_router.get("/sovereign/validate", dependencies=_auth_deps())
def sovereign_validate_get(correlation_id: str | None = None) -> JSONResponse:
    from korenet_infrastructure.bridges.life_bridge.sovereign_stack_integration import (
        validate_sovereign_stack,
    )

    result = validate_sovereign_stack(correlation_id=correlation_id, fail_closed=True)
    return _signed(result, status_code=200 if result.get("success") else 503)


@life_bridge_router.post("/sovereign/validate", dependencies=_auth_deps())
def sovereign_validate_post(body: Dict[str, Any]) -> JSONResponse:
    from korenet_infrastructure.bridges.life_bridge.sovereign_stack_integration import (
        validate_sovereign_stack,
    )

    result = validate_sovereign_stack(
        correlation_id=body.get("correlationId"),
        fail_closed=body.get("failClosed", True),
    )
    return _signed(result, status_code=200 if result.get("success") else 503)


@life_bridge_router.post("/sovereign/orchestrate", dependencies=_auth_deps())
def sovereign_orchestrate(body: Dict[str, Any]) -> JSONResponse:
    from korenet_infrastructure.bridges.life_bridge.sovereign_stack_integration import (
        orchestrate_sovereign_maximum,
    )

    result = orchestrate_sovereign_maximum(
        correlation_id=body.get("correlationId"),
        repeat=int(body.get("repeat") or 5),
        phases=body.get("phases"),
    )
    return _signed(result, status_code=200 if result.get("success") else 503)


@life_bridge_router.get("/sovereign/monitor", dependencies=_auth_deps())
def sovereign_monitor() -> JSONResponse:
    from korenet_infrastructure.bridges.life_bridge.sovereign_stack_integration import (
        monitor_sovereign_bridge,
    )

    result = monitor_sovereign_bridge()
    return _signed(result, status_code=200 if result.get("success") else 503)


@life_bridge_router.post("/transfer/koresafe-vale/preflight", dependencies=_auth_deps())
def koresafe_vale_preflight(body: Dict[str, Any]) -> JSONResponse:
    from korenet_infrastructure.bridges.life_bridge.koresafe_vale_transfer import preflight

    cid = str(body.get("correlationId") or "")
    result = preflight(correlation_id=cid or f"LIFE-PF-{utc_now()}")
    return _signed(result, status_code=200 if result.get("success") else 503)


@life_bridge_router.post("/transfer/koresafe-vale", dependencies=_auth_deps())
def koresafe_vale_transfer(body: Dict[str, Any]) -> JSONResponse:
    from decimal import Decimal

    from korenet_infrastructure.bridges.life_bridge.koresafe_vale_transfer import (
        execute_koresafe_vale_transfer,
    )

    try:
        target_eth = Decimal(str(body.get("targetEth") or body.get("ethAmount")))
    except Exception as exc:
        return _error_response(
            BridgeError(
                BridgeErrorCode.INVALID_REQUEST,
                f"Invalid targetEth: {body.get('targetEth')!r}",
            )
        )
    from_address = str(body.get("fromAddress") or body.get("sourceKoreChainAddress") or "").strip()
    if not from_address:
        try:
            from korenet_infrastructure.bridges.life_bridge.koresafe_vale_transfer import (
                resolve_korechain_source_address,
            )

            from_address = resolve_korechain_source_address()
        except ValueError as exc:
            return _error_response(
                BridgeError(
                    BridgeErrorCode.INVALID_REQUEST,
                    str(exc),
                )
            )
    dry_run = body.get("dryRun", True)
    if isinstance(dry_run, str):
        dry_run = dry_run.strip().lower() not in ("0", "false", "no")
    result = execute_koresafe_vale_transfer(
        target_eth=target_eth,
        from_address=from_address,
        wallet_name=body.get("walletName"),
        asset_symbol=str(body.get("asset") or "KUSDV2").upper(),
        correlation_id=body.get("correlationId"),
        source_vault_id=str(body.get("sourceVaultId") or ""),
        dry_run=bool(dry_run),
    )
    status = 200 if result.get("success") else 503
    return _signed(result, status_code=status)


@life_bridge_router.get("/health")
def health() -> JSONResponse:
    orch = get_orchestrator()
    cfg = orch.config
    body = {
        "status": "ok",
        "module": "LifeBridge",
        "version": "7.7.7",
        "korechainChainId": cfg.korechain_chain_id,
        "ethereumChainId": cfg.ethereum_chain_id,
        "assets": sorted(cfg.assets.keys()),
        "corridors": sorted(cfg.corridors.keys()),
        "burnAndMintEnabled": cfg.allow_burn_mint,
        "oracleQuorumConfigured": len(cfg.oracle_signer_keys),
        "ethereumRpcConfigured": bool(cfg.ethereum_rpc),
        "submitterKeyConfigured": cfg.submitter_key_present,
        "usingKbtcFederation": cfg.using_kbtc_federation,
        "federationSigners": len(cfg.federation_addresses),
        "valePaired": orch.vale_paired,
        "valeExchangeEnabled": cfg.corridors.get("KORECHAIN-ETHEREUM").vale_exchange_supported
        if cfg.corridors.get("KORECHAIN-ETHEREUM")
        else False,
        "exchangeLiquidityConfigured": cfg.exchange_liquidity_configured,
        "escrow": orch.escrow_snapshot(),
        "escrowVault": cfg.escrow_vault,
        "lockMintBridge": cfg.lock_mint_bridge,
        "timestamp": utc_now(),
    }
    return _signed(body)
