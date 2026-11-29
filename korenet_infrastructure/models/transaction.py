"""
KoreNet Transaction Model
Core transaction data structures used throughout the payment lifecycle.
"""
# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------

import uuid
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .payment_state import PaymentState, PaymentStateMachine

logger = logging.getLogger("KoreNet.Transaction")


def _generate_uetr() -> str:
    """Generate a UETR: UUID v4, lowercase, hyphenated, globally unique."""
    return str(uuid.uuid4())


@dataclass
class BankSlip:
    """Payment confirmation slip artifact."""

    slip_id: str
    slip_type: str  # EFT, SWIFT, bank_receipt, bank_pdf
    kore_id: str
    uetr: str
    captured_at: str
    artifact_path: Optional[str] = None
    artifact_hash: Optional[str] = None
    raw_data: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "slip_id": self.slip_id,
            "slip_type": self.slip_type,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "captured_at": self.captured_at,
            "artifact_path": self.artifact_path,
            "artifact_hash": self.artifact_hash,
        }


@dataclass
class TransactionLedgerRecord:
    """Single ledger entry for a transaction."""

    record_id: str
    kore_id: str
    uetr: str
    entry_type: str  # DEBIT or CREDIT
    amount: float
    currency: str
    account: str
    posted_at: str
    ledger_name: str
    status: str = "NOT_POSTED"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "entry_type": self.entry_type,
            "amount": self.amount,
            "currency": self.currency,
            "account": self.account,
            "posted_at": self.posted_at,
            "ledger_name": self.ledger_name,
            "status": self.status,
        }


@dataclass
class Transaction:
    """
    Full KoreNet transaction with lifecycle management.

    Every transaction carries:
    - A unique Kore ID
    - A UETR (UUID v4)
    - A PaymentStateMachine tracking its lifecycle
    - Ledger records, bank slips, and compliance artifacts
    """

    kore_id: str
    uetr: str = field(default_factory=_generate_uetr)
    amount: float = 0.0
    currency: str = "ZAR"
    sender_bic: str = ""
    receiver_bic: str = ""
    sender_name: str = ""
    beneficiary_name: str = ""
    beneficiary_account: str = ""
    beneficiary_country: str = "ZA"
    payment_type: str = "EFT"
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    state_machine: PaymentStateMachine = field(
        default_factory=PaymentStateMachine
    )
    ledger_records: List[TransactionLedgerRecord] = field(default_factory=list)
    bank_slip: Optional[BankSlip] = None
    compliance_result: Optional[Dict[str, Any]] = None
    route: Optional[Dict[str, Any]] = None
    escrow: Optional[Dict[str, Any]] = None
    settlement: Optional[Dict[str, Any]] = None
    reconciliation: Optional[Dict[str, Any]] = None
    paypack_path: Optional[str] = None
    visibility_broadcast: Optional[Dict[str, Any]] = None
    monitoring_events: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    # ── convenience properties ───────────────────────────────────────
    @property
    def state(self) -> PaymentState:
        return self.state_machine.state

    @property
    def is_settled(self) -> bool:
        return self.state == PaymentState.FINAL_SETTLED

    @property
    def risk_classification(self) -> str:
        if self.beneficiary_country.upper() == "ZA":
            return "domestic"
        return "international"

    # ── serialisation ────────────────────────────────────────────────
    def to_dict(self) -> Dict[str, Any]:
        return {
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "amount": self.amount,
            "currency": self.currency,
            "sender_bic": self.sender_bic,
            "receiver_bic": self.receiver_bic,
            "sender_name": self.sender_name,
            "beneficiary_name": self.beneficiary_name,
            "beneficiary_account": self.beneficiary_account,
            "beneficiary_country": self.beneficiary_country,
            "payment_type": self.payment_type,
            "risk_classification": self.risk_classification,
            "created_at": self.created_at,
            "current_state": self.state.value,
            "state_history": [r.to_dict() for r in self.state_machine.history],
            "ledger_records": [r.to_dict() for r in self.ledger_records],
            "bank_slip": self.bank_slip.to_dict() if self.bank_slip else None,
            "compliance_result": self.compliance_result,
            "route": self.route,
            "escrow": self.escrow,
            "settlement": self.settlement,
            "reconciliation": self.reconciliation,
            "paypack_path": self.paypack_path,
            "visibility_broadcast": self.visibility_broadcast,
            "monitoring_events": self.monitoring_events,
            "metadata": self.metadata,
        }
