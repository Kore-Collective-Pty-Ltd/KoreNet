# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Payment corridor: Standard Bank of South Africa -> Nedbank Limited (R302 full mesh)."""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
from dataclasses import dataclass, field
from datetime import datetime, timezone
import uuid


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class CorridorTransaction:
    txn_id: str = field(default_factory=lambda: f"COR-{uuid.uuid4().hex[:12].upper()}")
    from_bank: str = "Standard Bank of South Africa"
    to_bank: str = "Nedbank Limited"
    from_bic: str = "SBZAZAJJ"
    to_bic: str = "NEDSZAJJ"
    amount: float = 0.0
    currency: str = "ZAR"
    rail: str = "EFT"
    status: str = "NOT_EVIDENCED"
    created_at: str = field(default_factory=_utcnow)


class PaymentCorridorStandardToNedbankR302:
    """Standard Bank of South Africa -> Nedbank Limited payment corridor."""

    def __init__(self) -> None:
        self._transactions: list[CorridorTransaction] = []

    def create(self, amount: float = 0.0, rail: str = "EFT", **kwargs) -> CorridorTransaction:
        txn = CorridorTransaction(amount=amount, rail=rail)
        self._transactions.append(txn)
        return txn

    def get_dashboard(self) -> dict:
        return {
            "corridor": "standard_to_nedbank",
            "from_bank": "Standard Bank of South Africa",
            "to_bank": "Nedbank Limited",
            "from_bic": "SBZAZAJJ",
            "to_bic": "NEDSZAJJ",
            "total_transactions": len(self._transactions),
            "status": "ACTIVE",
        }
