"""Counterparty Registry - Production-grade service."""
from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords


@dataclass
class PaymentCounterpartyRegistryItem:
    counterparty_id: str = field(default_factory=lambda: f"PAY-{uuid.uuid4().hex[:10]}")
    name: str = ""
    bic: str = ""
    country: str = "ZA"
    risk_rating: str = "LOW"
    status: str = "ACTIVE"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"counterparty_id": self.counterparty_id, "name": self.name, "bic": self.bic, "country": self.country, "risk_rating": self.risk_rating, "status": self.status, "created_at": self.created_at}

class PaymentCounterpartyRegistry:
    def __init__(self) -> None:
        self._items = ScaffoldPersistedDict('payment_counterparty_registry', PaymentCounterpartyRegistryItem, id_field='item_id')
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, **kwargs: Any) -> PaymentCounterpartyRegistryItem:
        item = PaymentCounterpartyRegistryItem(**{k: v for k, v in kwargs.items() if hasattr(PaymentCounterpartyRegistryItem, k)})
        self._items[item.counterparty_id] = item
        return item
    def get(self, item_id: str) -> Optional[PaymentCounterpartyRegistryItem]:
        return self._items.get(item_id)
    def list_all(self) -> List[PaymentCounterpartyRegistryItem]:
        return sorted(self._items.values(), key=lambda x: x.created_at, reverse=True)
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._items.values())
        return {"total": len(items), "active": sum(1 for i in items if getattr(i, "status", "") == "ACTIVE"), "initialized_at": self._initialized_at}
