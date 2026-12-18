"""Global release / GFO / settlement orchestrator routes proxied to KoreNet.API."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, Optional, Tuple

from fastapi import APIRouter, Body, Depends, HTTPException, Request

from korenet_infrastructure.api.korenet_upstream_proxy import proxy_to_korenet_api
from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher
from korenet_infrastructure.payment import idempotency as _idem
from korenet_infrastructure.services.bofa_treasury_journal_service import (
    BofaTreasuryJournalService,
)

orchestrator_router = APIRouter(prefix="/api/v1", tags=["Orchestrator"])


# ---------------------------------------------------------------------------
# W11-SERVICES-INFRA: durable payment-idempotency guard on proxied dispatch.
#
# Every state-changing POST this router forwards to KoreNet.API can move money
# upstream (transfers/execute, settlement/execute, global release/resync,
# gfo777 force, corridor handoff). Each leg claims a durable
# (payment_id, instruction_hash) record BEFORE the upstream call via
# korenet_infrastructure/payment/idempotency.py (the W10 in-package helper
# over Scripts/payment_idempotency.py::PaymentGuard — same guard the
# rail_dispatcher and Scripts executors use).
#
# Identity doctrine (identical to W9/W10):
#   * payment_id = stable obligation identity only. A caller-supplied stable
#     reference (uetr / paymentId / transferId / settlementId / endToEndId /
#     instructionId / koreId) wins; otherwise a digest of the sanitized
#     instruction. Timestamps, UUIDs, correlation ids, nonces, signatures,
#     LICK material and run/batch/workflow ids are NEVER part of it.
#   * instruction = upstream path + sanitized economic body. Any mutation of
#     a claimed leg raises PaymentConflict — fail-closed, never a second
#     payment.
#   * Outcomes: upstream 2xx/3xx -> acknowledged; explicit upstream HTTP 4xx
#     -> rejected (safe retry); 5xx / transport errors / ambiguous bodies ->
#     indeterminate (never auto-resubmit).
#   * Guard unavailable or claim not "proceed" -> the request is NOT proxied
#     (fail closed); the caller gets an honest 503/409, never a silent pass.
# ---------------------------------------------------------------------------

# Keys that are volatile run/correlation material — stripped before hashing.
# Matched on the normalized key (lowercase, non-alnum removed) so compound
# names like "requestCorrelationId" are caught without over-stripping
# economic fields ("candidate"/"update"/"validate" are NOT volatile).
_IDEM_VOLATILE_EXACT = {
    "date", "time", "timestamp", "uuid", "guid", "nonce", "signature",
    "lick", "licksignature", "idempotencykey", "requestid", "traceid",
    "correlationid", "correlation", "runid", "batchid", "workflowid",
    "attempt", "attemptcount", "ttl", "expiresat", "createdat",
    "updatedat", "created", "modified", "sessionid", "token",
    "authtoken", "refreshtoken", "accesstoken", "clientsecret",
}
_IDEM_VOLATILE_SUFFIX = (
    "timestamp", "uuid", "nonce", "signature", "idempotencykey",
    "requestid", "traceid", "correlationid", "runid", "batchid",
    "workflowid", "expiresat", "createdat", "updatedat",
)


def _idem_is_volatile(key: str) -> bool:
    norm = re.sub(r"[^a-z0-9]", "", str(key).lower())
    if not norm:
        return False
    return norm in _IDEM_VOLATILE_EXACT or norm.endswith(_IDEM_VOLATILE_SUFFIX)

# Caller-supplied stable obligation references, checked in order.
_IDEM_STABLE_KEYS = (
    "uetr",
    "paymentId",
    "payment_id",
    "transferId",
    "transfer_id",
    "settlementId",
    "settlement_id",
    "endToEndId",
    "end_to_end_id",
    "instructionId",
    "instruction_id",
    "koreId",
    "kore_id",
)


def _idem_find_stable_id(node: Any, depth: int = 0) -> Optional[str]:
    """Depth-limited search for a caller-supplied stable payment reference."""
    if depth > 4:
        return None
    if isinstance(node, dict):
        for key in _IDEM_STABLE_KEYS:
            val = node.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
        for val in node.values():
            found = _idem_find_stable_id(val, depth + 1)
            if found:
                return found
    elif isinstance(node, list):
        for item in node[:25]:
            found = _idem_find_stable_id(item, depth + 1)
            if found:
                return found
    return None


def _idem_sanitize(node: Any, depth: int = 0) -> Any:
    """Recursively drop volatile keys so retries hash identically."""
    if depth > 8:
        return None
    if isinstance(node, dict):
        return {
            str(k): _idem_sanitize(v, depth + 1)
            for k, v in node.items()
            if not _idem_is_volatile(k)
        }
    if isinstance(node, list):
        return [_idem_sanitize(v, depth + 1) for v in node]
    return node


def _leg_identity(upstream_path: str, body: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """Return (payment_id, instruction) for a proxied dispatch leg."""
    tag = upstream_path.rstrip("/").rsplit("/", 1)[-1] or "dispatch"
    stable = _idem_find_stable_id(body)
    instruction: Dict[str, Any] = {
        "rail": "korenet_api_proxy",
        "upstream_path": upstream_path,
        "method": "POST",
        "body": _idem_sanitize(body),
    }
    if stable:
        payment_id = f"KIA:{tag}:{stable}"
    else:
        digest = hashlib.sha256(
            json.dumps(instruction, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()[:24]
        payment_id = f"KIA:{tag}:{digest}"
    return payment_id, instruction


async def _guarded_proxy_post(
    request: Request,
    path: str,
    body: Dict[str, Any],
) -> Any:
    """Claim -> proxy -> finish for a money-moving upstream POST."""
    payment_id, instruction = _leg_identity(path, body)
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
                "path": path,
            },
        )
    claim, claim_err = _idem.claim_or_none(
        guard, payment_id, instruction, channel="orchestrator_router"
    )
    if claim is None or getattr(claim, "status", None) != "proceed":
        cstatus = getattr(claim, "status", "error") if claim is not None else "error"
        raise HTTPException(
            status_code=409,
            detail={
                "error": f"IDEMPOTENT_{str(cstatus).upper()}",
                "message": (
                    f"Payment leg {payment_id} not dispatched: "
                    f"{getattr(claim, 'detail', '') or claim_err}"
                ),
                "paymentId": payment_id,
                "claimStatus": str(cstatus),
                "path": path,
            },
        )
    try:
        result = await proxy_to_korenet_api("POST", path, request, json_body=body)
    except HTTPException as exc:
        code = int(getattr(exc, "status_code", 0) or 0)
        outcome = (
            _idem.STATUS_REJECTED
            if 400 <= code < 500
            else _idem.STATUS_INDETERMINATE
        )
        _idem.finish_leg(
            guard, payment_id, instruction, outcome,
            detail=f"upstream HTTP {code}",
        )
        raise
    except Exception as exc:  # noqa: BLE001 - post-claim failure is indeterminate
        _idem.finish_leg(
            guard, payment_id, instruction, _idem.STATUS_INDETERMINATE,
            detail=f"proxy raised {type(exc).__name__}: {exc}",
        )
        raise

    # Upstream accepted the transport. An explicit success:false body on a 2xx
    # is an ambiguous business outcome -> indeterminate, never auto-resubmit.
    outcome = _idem.STATUS_ACKNOWLEDGED
    if isinstance(result, dict) and result.get("success") is False:
        outcome = _idem.STATUS_INDETERMINATE
    _idem.finish_leg(
        guard, payment_id, instruction, outcome,
        detail="upstream 2xx" if outcome == _idem.STATUS_ACKNOWLEDGED
        else "upstream 2xx with success=false body",
    )
    return result


async def _proxy_post(
    request: Request,
    path: str,
    body: Dict[str, Any],
) -> Any:
    return await proxy_to_korenet_api("POST", path, request, json_body=body)


def _rail_dispatcher(request: Request) -> Optional[RailDispatcher]:
    return getattr(request.app.state, "rail_dispatcher", None)


def _orchestrator_journal_service(
    rail_dispatcher: Optional[RailDispatcher] = Depends(_rail_dispatcher),
) -> BofaTreasuryJournalService:
    return BofaTreasuryJournalService(rail_dispatcher=rail_dispatcher)


@orchestrator_router.post("/orchestrator/global/release/preflight")
async def global_release_preflight(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _proxy_post(request, "/api/v1/orchestrator/global/release/preflight", body)


@orchestrator_router.post("/orchestrator/global/release")
async def global_release(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _guarded_proxy_post(request, "/api/v1/orchestrator/global/release", body)


@orchestrator_router.post("/orchestrator/global/resync")
async def global_resync(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _guarded_proxy_post(request, "/api/v1/orchestrator/global/resync", body)


@orchestrator_router.post("/orchestrator/global/resync/integrate")
async def global_resync_integrate(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _guarded_proxy_post(request, "/api/v1/orchestrator/global/resync/integrate", body)


@orchestrator_router.post("/orchestrator/global/resync/seal")
async def global_resync_seal(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _guarded_proxy_post(request, "/api/v1/orchestrator/global/resync/seal", body)


@orchestrator_router.post("/orchestrator/global/resync/broadcast")
async def global_resync_broadcast(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _guarded_proxy_post(request, "/api/v1/orchestrator/global/resync/broadcast", body)


@orchestrator_router.post("/orchestrator/gfo777/force")
async def gfo777_force(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _guarded_proxy_post(request, "/api/v1/orchestrator/gfo777/force", body)


@orchestrator_router.post("/transfers/execute")
async def transfers_execute(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _guarded_proxy_post(request, "/api/v1/transfers/execute", body)


@orchestrator_router.post("/settlement/execute")
async def settlement_execute(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _guarded_proxy_post(request, "/api/v1/settlement/execute", body)


@orchestrator_router.post("/fleet/corridors/metrobank/handoff")
async def metrobank_corridor_handoff(
    request: Request,
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Any:
    return await _guarded_proxy_post(request, "/api/v1/fleet/corridors/metrobank/handoff", body)
