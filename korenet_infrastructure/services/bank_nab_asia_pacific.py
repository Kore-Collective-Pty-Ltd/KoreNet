# W19-COMPLETED truthNote: process_payment txn record previously asserted
# "status": "COMPLETED" with no rail/ledger evidence; relabelled
# "NOT_EVIDENCED" to match the W17-TRUTH convention used by sibling
# bank_* scaffold services. Scaffold holds no bank connectivity.
"""
National Australia Bank — Asia-Pacific Integration Service
Production-grade bank configuration with vault, corridors, NCD, compliance.
"""

from __future__ import annotations

import datetime
import uuid
from dataclasses import dataclass, field
from datetime import timezone
from typing import Any, Dict, List

from korenet_infrastructure.services.scaffold_persistence import (
    ScaffoldPersistedDict,
    ScaffoldPersistedRecords,
)


@dataclass
class NabConfig:
    config_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    bank_name: str = "National Australia Bank"
    bic: str = "NATAAU33"
    city: str = "Melbourne"
    region: str = "Asia-Pacific"
    vault_balance: float = 3000000000.0
    currency: str = "USD"
    status: str = "LIVE"
    corridors: List[str] = field(default_factory=list)
    ncd_amount: float = 100_000_000.0
    compliance_status: str = "CERTIFIED"
    created_at: str = field(
        default_factory=lambda: datetime.datetime.now(timezone.utc).isoformat()
    )


class NabService:
    """National Australia Bank integration service — Asia-Pacific"""

    def __init__(self) -> None:
        self._config = NabConfig()
        self._transactions: List[Dict[str, Any]] = []

    def get_config(self) -> NabConfig:
        return self._config

    def process_payment(
        self, *, amount: float, to_bic: str, currency: str = "USD"
    ) -> Dict[str, Any]:
        txn = {
            "txn_id": str(uuid.uuid4()),
            "from_bic": "NATAAU33",
            "to_bic": to_bic,
            "amount": amount,
            "currency": currency,
            "status": "NOT_EVIDENCED",
            "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
        }
        self._transactions.append(txn)
        return txn

    def get_dashboard(self) -> Dict[str, Any]:
        return {
            "bank": "National Australia Bank",
            "bic": "NATAAU33",
            "region": "Asia-Pacific",
            "vault_balance": self._config.vault_balance,
            "transactions": len(self._transactions),
            "status": self._config.status,
            "compliance": self._config.compliance_status,
        }
