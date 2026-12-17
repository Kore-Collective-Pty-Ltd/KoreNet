"""Payment Chain Tracker - Round 20 Feature 3"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class PaymentChain:
    chain_id: str = field(default_factory=lambda: f"PCH-{uuid.uuid4().hex[:10]}")
    root_kore_id: str = ""
    linked_kore_ids: List[str] = field(default_factory=list)
    chain_type: str = "SPLIT"
    total_amount_zar: float = 0.0
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"chain_id": self.chain_id, "root_kore_id": self.root_kore_id, "linked_kore_ids": self.linked_kore_ids, "chain_type": self.chain_type, "total_amount_zar": self.total_amount_zar, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentChainTracker:
    """Manages payment chain tracker."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-chain-tracker", PaymentChain)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, root_kore_id: str = "", linked_kore_ids: Optional[List] = None, chain_type: str = "", total_amount_zar: float = 0.0, tenant_id: str = "") -> PaymentChain:
        item = PaymentChain(root_kore_id=root_kore_id, linked_kore_ids=linked_kore_ids or [], chain_type=chain_type, total_amount_zar=total_amount_zar, tenant_id=tenant_id)
        self._store[item.chain_id] = item
        return item
    def get(self, chain_id: str) -> Optional[PaymentChain]:
        return self._store.get(chain_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[PaymentChain]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
