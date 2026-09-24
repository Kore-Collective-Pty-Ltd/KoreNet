"""Governance, entitlement, and corridor policy enforcement for the bridge."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from korenet_infrastructure.api.business_module_base import persist_event, utc_now

from .config import AssetDefinition, CorridorPolicy, LifeBridgeConfig
from .models import BridgeError, BridgeErrorCode, BridgeLane, BridgeRequest

logger = logging.getLogger("KoreNet.LifeBridge.Governance")

_GOVERNANCE_MODULE = "life-bridge-governance"


def enforce_bridge_governance(
    request: BridgeRequest,
    *,
    asset: AssetDefinition,
    corridor: CorridorPolicy,
    lane: BridgeLane,
    config: LifeBridgeConfig,
) -> Dict[str, Any]:
    """Run entitlement + corridor + lane policy checks before escrow/lock.

    Returns immutable approval evidence bound to the transfer.
    Fail-closed on any rejection.
    """
    if lane == BridgeLane.VALE_EXCHANGE:
        if not _vale_exchange_enabled(config):
            raise BridgeError(
                BridgeErrorCode.LANE_NOT_ALLOWED,
                "VALE_EXCHANGE lane is disabled by governance "
                "(LIFE_BRIDGE_VALE_EXCHANGE must be true and exchange endpoint configured).",
                http_status=403,
                context={"lane": lane.value},
            )
        if lane not in asset.lanes_allowed:
            raise BridgeError(
                BridgeErrorCode.LANE_NOT_ALLOWED,
                f"Asset {asset.symbol} does not permit VALE_EXCHANGE.",
                http_status=403,
            )

    if request.policy_envelope_id:
        envelope_ok = _validate_policy_envelope(request.policy_envelope_id)
        if not envelope_ok:
            raise BridgeError(
                BridgeErrorCode.GOVERNANCE_DENIED,
                f"Policy envelope {request.policy_envelope_id!r} rejected.",
                http_status=403,
                context={"policyEnvelopeId": request.policy_envelope_id},
            )

    if request.requestor_id and not _validate_requestor_entitlement(request):
        raise BridgeError(
            BridgeErrorCode.GOVERNANCE_DENIED,
            f"Requestor {request.requestor_id!r} lacks bridge entitlement.",
            http_status=403,
            context={"requestorId": request.requestor_id},
        )

    evidence = {
        "transferId": request.transfer_id,
        "correlationId": request.correlation_id,
        "asset": asset.symbol,
        "corridor": corridor.corridor,
        "lane": lane.value,
        "policyEnvelopeId": request.policy_envelope_id or None,
        "requestorId": request.requestor_id or None,
        "approvedAt": utc_now(),
        "outcome": "APPROVED",
    }
    persist_event(
        _GOVERNANCE_MODULE,
        "bridge.authorized",
        request.transfer_id,
        evidence,
    )
    logger.info(
        "Bridge governance approved transferId=%s lane=%s",
        request.transfer_id,
        lane.value,
    )
    return evidence


def _vale_exchange_enabled(config: LifeBridgeConfig) -> bool:
    flag = os.environ.get("LIFE_BRIDGE_VALE_EXCHANGE", "true").strip().lower() == "true"
    endpoint = os.environ.get(
        "EXCHANGE_LIQUIDITY_URL",
        os.environ.get("EXCHANGE_LIQUIDITY_HTTP_URL", ""),
    ).strip()
    return flag and (bool(endpoint) or config.exchange_liquidity_configured)


def _validate_policy_envelope(envelope_id: str) -> bool:
    """Validate an active policy envelope id (fail-closed when strict mode on)."""
    strict = os.environ.get("LIFE_BRIDGE_POLICY_STRICT", "false").strip().lower() == "true"
    if not strict:
        return bool(envelope_id.strip())
    allowed_prefix = os.environ.get("LIFE_BRIDGE_POLICY_PREFIX", "POL-")
    return envelope_id.startswith(allowed_prefix)


def _validate_requestor_entitlement(request: BridgeRequest) -> bool:
    """Basic KoreID/requestor entitlement gate."""
    blocked = os.environ.get("LIFE_BRIDGE_BLOCKED_REQUESTORS", "")
    if blocked:
        blocked_set = {r.strip() for r in blocked.split(",") if r.strip()}
        if request.requestor_id in blocked_set:
            return False
    return bool(request.requestor_id.strip())
