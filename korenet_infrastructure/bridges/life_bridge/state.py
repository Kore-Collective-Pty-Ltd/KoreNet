"""Bridge transfer state machine with durable persistence and replay safety."""

from __future__ import annotations

from decimal import Decimal
from typing import Dict, Optional, Set

from korenet_infrastructure.api.business_module_base import persist_event, utc_now

from .models import (
    BridgeDirection,
    BridgeError,
    BridgeErrorCode,
    BridgeLane,
    BridgeRequest,
    BridgeTransferRecord,
    BridgeTransferStatus,
)

_STATE_MODULE = "life-bridge-state"

# Valid transitions: from_status -> {allowed next statuses}
_TRANSITIONS: Dict[BridgeTransferStatus, Set[BridgeTransferStatus]] = {
    BridgeTransferStatus.RECEIVED: {
        BridgeTransferStatus.AUTHENTICATED,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.HALTED,
    },
    BridgeTransferStatus.AUTHENTICATED: {
        BridgeTransferStatus.AUTHORIZED,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.HALTED,
    },
    BridgeTransferStatus.AUTHORIZED: {
        BridgeTransferStatus.QUOTED,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.HALTED,
    },
    BridgeTransferStatus.QUOTED: {
        BridgeTransferStatus.SOURCE_LOCK_PENDING,
        BridgeTransferStatus.EXCHANGE_ROUTE_QUOTED,
        BridgeTransferStatus.BRIDGE_EXECUTION_PENDING,
        BridgeTransferStatus.PROOF_PENDING,
        BridgeTransferStatus.LIFE_POSTED,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.HALTED,
    },
    BridgeTransferStatus.SOURCE_LOCK_PENDING: {
        BridgeTransferStatus.SOURCE_LOCKED,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.ROLLBACK_PENDING,
    },
    BridgeTransferStatus.SOURCE_LOCKED: {
        BridgeTransferStatus.EXCHANGE_EXECUTION_STARTED,
        BridgeTransferStatus.SETTLEMENT_PENDING,
        BridgeTransferStatus.BRIDGE_EXECUTION_PENDING,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.ROLLBACK_PENDING,
    },
    BridgeTransferStatus.EXCHANGE_ROUTE_QUOTED: {
        BridgeTransferStatus.EXCHANGE_EXECUTION_STARTED,
        BridgeTransferStatus.EXCHANGE_ORDER_SUBMITTED,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.ROLLBACK_PENDING,
    },
    BridgeTransferStatus.EXCHANGE_EXECUTION_STARTED: {
        BridgeTransferStatus.EXCHANGE_ROUTE_QUOTED,
        BridgeTransferStatus.EXCHANGE_ORDER_SUBMITTED,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.ROLLBACK_PENDING,
    },
    BridgeTransferStatus.EXCHANGE_ORDER_SUBMITTED: {
        BridgeTransferStatus.EXCHANGE_ORDER_FILLED,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.ROLLBACK_PENDING,
    },
    BridgeTransferStatus.EXCHANGE_ORDER_FILLED: {
        BridgeTransferStatus.EXCHANGE_WITHDRAWAL_SUBMITTED,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.ROLLBACK_PENDING,
    },
    BridgeTransferStatus.EXCHANGE_WITHDRAWAL_SUBMITTED: {
        BridgeTransferStatus.EXCHANGE_WITHDRAWAL_CONFIRMED,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.ROLLBACK_PENDING,
    },
    BridgeTransferStatus.EXCHANGE_WITHDRAWAL_CONFIRMED: {
        BridgeTransferStatus.DESTINATION_FINALITY_CONFIRMED,
        BridgeTransferStatus.FAILED,
    },
    BridgeTransferStatus.BRIDGE_EXECUTION_PENDING: {
        BridgeTransferStatus.DESTINATION_SUBMITTED,
        BridgeTransferStatus.PROOF_PENDING,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.ROLLBACK_PENDING,
    },
    BridgeTransferStatus.DESTINATION_SUBMITTED: {
        BridgeTransferStatus.DESTINATION_CONFIRMED,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.ROLLBACK_PENDING,
    },
    BridgeTransferStatus.DESTINATION_CONFIRMED: {
        BridgeTransferStatus.DESTINATION_FINALITY_CONFIRMED,
        BridgeTransferStatus.FAILED,
    },
    BridgeTransferStatus.DESTINATION_FINALITY_CONFIRMED: {
        BridgeTransferStatus.PROOF_PENDING,
        BridgeTransferStatus.FAILED,
    },
    BridgeTransferStatus.PROOF_PENDING: {
        BridgeTransferStatus.PROOF_VERIFIED,
        BridgeTransferStatus.FAILED,
        BridgeTransferStatus.HALTED,
    },
    BridgeTransferStatus.PROOF_VERIFIED: {
        BridgeTransferStatus.SETTLEMENT_PENDING,
        BridgeTransferStatus.RECONCILED,
        BridgeTransferStatus.FAILED,
    },
    BridgeTransferStatus.SETTLEMENT_PENDING: {
        BridgeTransferStatus.PROOF_PENDING,
        BridgeTransferStatus.EXCHANGE_EXECUTION_STARTED,
        BridgeTransferStatus.SOURCE_LOCK_PENDING,
        BridgeTransferStatus.FAILED,
    },
    BridgeTransferStatus.LIFE_POSTED: {
        BridgeTransferStatus.RECONCILED,
        BridgeTransferStatus.SETTLEMENT_PENDING,
        BridgeTransferStatus.SOURCE_LOCK_PENDING,
        BridgeTransferStatus.FAILED,
    },
    BridgeTransferStatus.RECONCILED: {
        BridgeTransferStatus.ANCHORED,
        BridgeTransferStatus.FAILED,
    },
    BridgeTransferStatus.ANCHORED: {
        BridgeTransferStatus.RELEASED,
        BridgeTransferStatus.FAILED,
    },
    BridgeTransferStatus.RELEASED: {
        BridgeTransferStatus.COMPLETED,
        BridgeTransferStatus.FAILED,
    },
    BridgeTransferStatus.ROLLBACK_PENDING: {
        BridgeTransferStatus.ROLLED_BACK,
        BridgeTransferStatus.HALTED,
        BridgeTransferStatus.FAILED,
    },
    BridgeTransferStatus.ROLLED_BACK: set(),
    BridgeTransferStatus.COMPLETED: set(),
    BridgeTransferStatus.FAILED: set(),
    BridgeTransferStatus.HALTED: set(),
}


class BridgeStateStore:
    """Persists and validates bridge transfer state transitions."""

    def __init__(self) -> None:
        self._records: Dict[str, BridgeTransferRecord] = {}

    def get(self, transfer_id: str) -> Optional[BridgeTransferRecord]:
        return self._records.get(transfer_id)

    def init_from_request(
        self,
        request: BridgeRequest,
        *,
        lane: BridgeLane,
    ) -> BridgeTransferRecord:
        source_chain = (
            "korechain"
            if request.direction == BridgeDirection.KORECHAIN_TO_ETHEREUM
            else "ethereum"
        )
        dest_chain = (
            "ethereum"
            if request.direction == BridgeDirection.KORECHAIN_TO_ETHEREUM
            else "korechain"
        )
        now = utc_now()
        record = BridgeTransferRecord(
            bridge_transfer_id=request.transfer_id,
            correlation_id=request.correlation_id,
            causation_id=request.causation_id,
            source_chain=source_chain,
            destination_chain=dest_chain,
            asset_id=request.asset_symbol,
            asset_type=request.asset_symbol,
            execution_lane=lane.value,
            amount=request.amount,
            sender=request.from_address,
            recipient=request.to_address,
            settlement_status=BridgeTransferStatus.RECEIVED,
            source_vault_id=request.source_vault_id,
            destination_contract_or_wallet=request.to_address,
            creditor_name=request.creditor_name,
            creditor_account=request.creditor_account,
            creditor_bic=request.creditor_bic,
            ultimate_creditor=request.ultimate_creditor,
            timestamps={"received": now},
        )
        self._records[request.transfer_id] = record
        self._persist(record, "init")
        return record

    def transition(
        self,
        transfer_id: str,
        new_status: BridgeTransferStatus,
        *,
        updates: Optional[Dict[str, object]] = None,
    ) -> BridgeTransferRecord:
        record = self._records.get(transfer_id)
        if record is None:
            raise BridgeError(
                BridgeErrorCode.INVALID_REQUEST,
                f"Unknown transfer state for {transfer_id}.",
                http_status=404,
            )
        current = record.settlement_status
        allowed = _TRANSITIONS.get(current, set())
        if new_status not in allowed:
            raise BridgeError(
                BridgeErrorCode.LAYER_GATE_VIOLATION,
                f"Invalid state transition {current.value} -> {new_status.value}.",
                http_status=409,
                context={"transferId": transfer_id},
            )
        record.settlement_status = new_status
        record.timestamps[new_status.value.lower()] = utc_now()
        if updates:
            for key, value in updates.items():
                if hasattr(record, key):
                    setattr(record, key, value)
        self._persist(record, f"transition:{new_status.value}")
        return record

    def _persist(self, record: BridgeTransferRecord, action: str) -> None:
        persist_event(
            _STATE_MODULE,
            action,
            record.bridge_transfer_id,
            record.to_dict(),
        )


_store: Optional[BridgeStateStore] = None


def get_state_store() -> BridgeStateStore:
    global _store
    if _store is None:
        _store = BridgeStateStore()
    return _store


def reset_state_store() -> None:
    """Reset the process-wide store (test isolation)."""
    global _store
    _store = BridgeStateStore()
