"""Startup recovery / replay for in-flight bridge transfers."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from korenet_infrastructure.api.business_module_base import get_fabric_db, parse_payload

from .models import BridgeTransferStatus
from .state import BridgeStateStore, get_state_store

logger = logging.getLogger("KoreNet.LifeBridge.Recovery")

_STATE_MODULE = "life-bridge-state"
_RESUMABLE = {
    BridgeTransferStatus.EXCHANGE_ORDER_SUBMITTED,
    BridgeTransferStatus.EXCHANGE_ORDER_FILLED,
    BridgeTransferStatus.EXCHANGE_WITHDRAWAL_SUBMITTED,
    BridgeTransferStatus.EXCHANGE_WITHDRAWAL_CONFIRMED,
    BridgeTransferStatus.DESTINATION_SUBMITTED,
    BridgeTransferStatus.BRIDGE_EXECUTION_PENDING,
}


def load_persisted_states(limit: int = 5000) -> List[Dict[str, Any]]:
    """Load latest persisted bridge state snapshots from the audit store."""
    events = get_fabric_db().get_audit_trail(module=_STATE_MODULE, limit=limit)
    by_id: Dict[str, Dict[str, Any]] = {}
    for ev in events:
        tid = ev.get("entity_id") or ""
        payload = parse_payload(ev.get("details", ""))
        if tid:
            by_id[tid] = payload
    return list(by_id.values())


def find_resumable_transfers(
    store: Optional[BridgeStateStore] = None,
) -> List[Dict[str, Any]]:
    """Return transfers that need deterministic resume after restart."""
    snapshots = load_persisted_states()
    resumable: List[Dict[str, Any]] = []
    for snap in snapshots:
        status_raw = snap.get("settlementStatus") or ""
        try:
            status = BridgeTransferStatus(status_raw)
        except ValueError:
            continue
        if status in _RESUMABLE:
            resumable.append(snap)
    logger.info("Found %d resumable bridge transfers", len(resumable))
    return resumable


def resume_transfer(transfer_id: str) -> Dict[str, Any]:
    """Resume a single in-flight transfer (exchange lane only today).

    Returns a status envelope; does not duplicate withdrawals when state
    indicates withdrawal already submitted/confirmed.
    """
    from .exchange import ValeExchangeExecutor
    from .config import load_config
    from .models import BridgeDirection, BridgeRequest

    snapshots = {s.get("bridgeTransferId"): s for s in load_persisted_states()}
    snap = snapshots.get(transfer_id)
    if not snap:
        return {"transferId": transfer_id, "action": "NOT_FOUND"}

    status = BridgeTransferStatus(snap.get("settlementStatus"))
    if status not in _RESUMABLE:
        return {
            "transferId": transfer_id,
            "action": "NOOP",
            "reason": f"Status {status.value} is not resumable.",
        }

    identifier_field = {
        BridgeTransferStatus.EXCHANGE_ORDER_SUBMITTED: "exchangeOrderId",
        BridgeTransferStatus.EXCHANGE_WITHDRAWAL_SUBMITTED: "exchangeWithdrawalRef",
    }.get(status)
    if identifier_field is not None:
        identifier = snap.get(identifier_field)
        if not isinstance(identifier, str) or not identifier.strip():
            return {
                "transferId": transfer_id,
                "action": "HALT",
                "reason": f"Missing or invalid {identifier_field}; manual operator review required.",
                "status": status.value,
            }

    cfg = load_config()
    executor = ValeExchangeExecutor(cfg, state_store=get_state_store())
    request = BridgeRequest(
        direction=BridgeDirection.KORECHAIN_TO_ETHEREUM,
        asset_symbol=str(snap.get("assetId") or "KUSDV2"),
        amount=__import__("decimal").Decimal(str(snap.get("amount") or "0")),
        from_address=str(snap.get("sender") or ""),
        to_address=str(snap.get("recipient") or ""),
        corridor="KORECHAIN-ETHEREUM",
        transfer_id=transfer_id,
        correlation_id=str(snap.get("correlationId") or transfer_id),
    )

    if status == BridgeTransferStatus.EXCHANGE_WITHDRAWAL_SUBMITTED:
        ref = str(snap.get("exchangeWithdrawalRef") or "")
        confirmed = executor._wait_withdrawal_confirm("ETH", ref)  # noqa: SLF001
        return {"transferId": transfer_id, "action": "WITHDRAWAL_RESUMED", "result": confirmed}

    if status == BridgeTransferStatus.EXCHANGE_ORDER_SUBMITTED:
        order_id = str(snap.get("exchangeOrderId") or "")
        filled = executor._wait_order_fill(order_id)  # noqa: SLF001
        return {"transferId": transfer_id, "action": "ORDER_RESUMED", "result": filled}

    return {
        "transferId": transfer_id,
        "action": "HALT",
        "reason": "Ambiguous resume point - manual operator review required.",
        "status": status.value,
    }
