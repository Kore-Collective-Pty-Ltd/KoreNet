"""CanadaCorridorNationalBankToScotiabankR306 - Production-grade service."""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field, fields
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass
class CanadaCorridorNationalBankToScotiabankR306Item:
    item_id: str = field(default_factory=lambda: f"PAY-{uuid.uuid4().hex[:12]}")
    name: str = ""
    category: str = ""
    description: str = "Payment corridor National Bank of Canada -> Bank of Nova Scotia via Lynx RTGS"
    value: float = 0.0
    priority: int = 1
    status: str = "ACTIVE"
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "item_id": self.item_id,
            "name": self.name,
            "category": self.category,
            "description": self.description,
            "value": self.value,
            "priority": self.priority,
            "status": self.status,
            "metadata": self.metadata,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class CanadaCorridorNationalBankToScotiabankR306:
    """Payment corridor National Bank of Canada -> Bank of Nova Scotia via Lynx RTGS"""

    def __init__(self) -> None:
        self._items = ScaffoldPersistedDict('payment_canada_corridor_national_bank_to_scotiabank_r306', CanadaCorridorNationalBankToScotiabankR306Item, id_field='item_id')
        self._initialized_at = datetime.now(timezone.utc).isoformat()
        self._operation_count = 0

    def create(self, **kwargs: Any) -> CanadaCorridorNationalBankToScotiabankR306Item:
        valid_fields = {f.name for f in fields(CanadaCorridorNationalBankToScotiabankR306Item)} - {"item_id", "created_at", "updated_at"}
        item = CanadaCorridorNationalBankToScotiabankR306Item(**{k: v for k, v in kwargs.items() if k in valid_fields})
        self._items[item.item_id] = item
        self._operation_count += 1
        return item

    def get(self, item_id: str) -> Optional[CanadaCorridorNationalBankToScotiabankR306Item]:
        return self._items.get(item_id)

    def list_all(self) -> List[CanadaCorridorNationalBankToScotiabankR306Item]:
        return list(self._items.values())

    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._items.values())
        status_breakdown: Dict[str, int] = {}
        for i in items:
            s = i.status
            status_breakdown[s] = status_breakdown.get(s, 0) + 1
        return {
            "service": "CanadaCorridorNationalBankToScotiabankR306",
            "total": len(items),
            "operation_count": self._operation_count,
            "initialized_at": self._initialized_at,
            "items": [i.to_dict() for i in items],
            "status_breakdown": status_breakdown,
        }
