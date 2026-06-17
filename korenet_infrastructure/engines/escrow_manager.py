"""
KoreNet Escrow Manager
Manages escrow lock/release lifecycle for payments.
"""

import uuid
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.EscrowManager")


class EscrowManager:
    """
    Manages the escrow lifecycle for KoreNet transactions.

    Escrow flow:
      OPEN -> LOCK -> RELEASE (on settlement) or CANCEL (on failure)
    """

    def __init__(self) -> None:
        self._escrows: Dict[str, Dict[str, Any]] = {}
        logger.info("EscrowManager initialized")

    def open_escrow(
        self,
        kore_id: str,
        uetr: str,
        amount: float,
        currency: str,
        sender_account: str,
        receiver_account: str,
    ) -> Dict[str, Any]:
        """Open a new escrow for a transaction."""
        escrow_id = f"ESC-{uuid.uuid4()}"
        escrow = {
            "escrow_id": escrow_id,
            "kore_id": kore_id,
            "uetr": uetr,
            "amount": amount,
            "currency": currency,
            "sender_account": sender_account,
            "receiver_account": receiver_account,
            "status": "OPEN",
            "opened_at": datetime.now(timezone.utc).isoformat(),
            "locked_at": None,
            "released_at": None,
            "cancelled_at": None,
        }
        self._escrows[escrow_id] = escrow
        logger.info("Escrow opened: %s for %s", escrow_id, kore_id)
        return escrow

    def lock_escrow(self, escrow_id: str) -> Dict[str, Any]:
        """Lock an open escrow (funds held)."""
        escrow = self._escrows.get(escrow_id)
        if not escrow:
            raise ValueError(f"Escrow {escrow_id} not found")
        if escrow["status"] != "OPEN":
            raise ValueError(f"Escrow {escrow_id} is {escrow['status']}, expected OPEN")
        escrow["status"] = "LOCKED"
        escrow["locked_at"] = datetime.now(timezone.utc).isoformat()
        logger.info("Escrow locked: %s", escrow_id)
        return escrow

    def release_escrow(self, escrow_id: str) -> Dict[str, Any]:
        """Release a locked escrow (settlement complete)."""
        escrow = self._escrows.get(escrow_id)
        if not escrow:
            raise ValueError(f"Escrow {escrow_id} not found")
        if escrow["status"] != "LOCKED":
            raise ValueError(f"Escrow {escrow_id} is {escrow['status']}, expected LOCKED")
        escrow["status"] = "RELEASED"
        escrow["released_at"] = datetime.now(timezone.utc).isoformat()
        logger.info("Escrow released: %s", escrow_id)
        return escrow

    def cancel_escrow(self, escrow_id: str, reason: str = "") -> Dict[str, Any]:
        """Cancel an escrow (transaction failed)."""
        escrow = self._escrows.get(escrow_id)
        if not escrow:
            raise ValueError(f"Escrow {escrow_id} not found")
        if escrow["status"] in ("RELEASED", "CANCELLED"):
            raise ValueError(f"Escrow {escrow_id} already {escrow['status']}")
        escrow["status"] = "CANCELLED"
        escrow["cancelled_at"] = datetime.now(timezone.utc).isoformat()
        escrow["cancel_reason"] = reason
        logger.info("Escrow cancelled: %s reason=%s", escrow_id, reason)
        return escrow

    def get_escrow(self, escrow_id: str) -> Optional[Dict[str, Any]]:
        return self._escrows.get(escrow_id)

    def find_by_kore_id(self, kore_id: str) -> Optional[Dict[str, Any]]:
        for esc in self._escrows.values():
            if esc["kore_id"] == kore_id:
                return esc
        return None

    def to_dict(self) -> Dict[str, Any]:
        statuses = {}
        for esc in self._escrows.values():
            statuses[esc["status"]] = statuses.get(esc["status"], 0) + 1
        return {
            "total_escrows": len(self._escrows),
            "statuses": statuses,
        }
