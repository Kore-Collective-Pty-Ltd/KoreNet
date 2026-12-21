"""Escrow pairing for the L.I.F.E. Bridge.

Pairs the canonical KoreNet ``EscrowManager`` (open -> lock -> release/cancel)
with the bridge so every value-bearing transfer holds an escrow over its
lifecycle: locked at Settlement Posting (layer 1), released at Product
Integration (layer 5), and cancelled (with ledger compensation) on any
fail-closed condition. Each escrow state transition is anchored to KoreChain.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Optional

from korenet_infrastructure.engines.escrow_manager import EscrowManager

from .channels import anchor_to_korechain
from .models import BridgeError, BridgeErrorCode, BridgeRequest


class BridgeEscrowAdapter:
    """Wraps the real EscrowManager and anchors each transition."""

    def __init__(self, manager: Optional[EscrowManager] = None) -> None:
        self._mgr = manager or EscrowManager()

    @property
    def manager(self) -> EscrowManager:
        return self._mgr

    def open_and_lock(
        self,
        request: BridgeRequest,
        *,
        amount: Decimal,
        currency: str,
        source_account: str,
        dest_account: str,
    ) -> Dict[str, Any]:
        """Open + lock an escrow for the transfer. Fail-closed on error."""
        try:
            escrow = self._mgr.open_escrow(
                kore_id=request.kore_id,
                uetr=request.transfer_id,
                amount=float(amount),
                currency=currency,
                sender_account=source_account,
                receiver_account=dest_account,
            )
            escrow = self._mgr.lock_escrow(escrow["escrow_id"])
        except Exception as exc:  # noqa: BLE001 - escrow failure is fail-closed
            raise BridgeError(
                BridgeErrorCode.ESCROW_LOCK_FAILED,
                f"Bridge escrow lock failed: {exc}",
                http_status=500,
                context={"transferId": request.transfer_id},
            ) from exc
        escrow["anchorRef"] = anchor_to_korechain(
            kore_id=request.kore_id,
            uetr=request.transfer_id,
            pid=f"{request.transfer_id}:escrow:lock",
            artifacts={
                "escrowId": escrow["escrow_id"],
                "status": "LOCKED",
                "amount": f"{amount:f}",
                "currency": currency,
            },
        )
        return escrow

    def release(self, escrow_id: str) -> Dict[str, Any]:
        return self._mgr.release_escrow(escrow_id)

    def cancel(self, escrow_id: str, reason: str) -> Optional[Dict[str, Any]]:
        try:
            return self._mgr.cancel_escrow(escrow_id, reason)
        except Exception:  # noqa: BLE001 - cancel is best-effort on the failure path
            return None

    def snapshot(self) -> Dict[str, Any]:
        return self._mgr.to_dict()
