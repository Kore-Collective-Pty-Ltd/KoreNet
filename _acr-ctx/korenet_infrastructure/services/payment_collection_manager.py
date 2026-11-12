"""Payment Collection Manager - Round 31 Feature 5"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class CollectionRequest:
    collection_id: str = field(default_factory=lambda: f"PCM-{uuid.uuid4().hex[:10]}")
    debtor_account: str = ""
    creditor_account: str = ""
    amount_zar: float = 0.0
    mandate_ref: str = ""
    status: str = "PENDING"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"collection_id": self.collection_id, "debtor_account": self.debtor_account, "creditor_account": self.creditor_account, "amount_zar": self.amount_zar, "mandate_ref": self.mandate_ref, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentCollectionManager:
    """Manages payment collection manager."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-collection-manager", CollectionRequest)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, debtor_account: str = "", creditor_account: str = "", amount_zar: float = 0.0, mandate_ref: str = "", status: str = "", tenant_id: str = "") -> CollectionRequest:
        item = CollectionRequest(debtor_account=debtor_account, creditor_account=creditor_account, amount_zar=amount_zar, mandate_ref=mandate_ref, status=status, tenant_id=tenant_id)
        self._store[item.collection_id] = item
        return item
    def get(self, collection_id: str) -> Optional[CollectionRequest]:
        return self._store.get(collection_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[CollectionRequest]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
