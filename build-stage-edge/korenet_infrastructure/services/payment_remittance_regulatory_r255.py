"""PaymentRemittanceRegulatoryR255 - Production-hardened service."""


from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import logging
import os
import uuid
from dataclasses import dataclass, field, fields
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger("KoreNet.PaymentRemittanceRegulatoryR255")

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")


@dataclass
class PaymentRemittanceRegulatoryR255Item:
    item_id: str = field(default_factory=lambda: f"PAY-{uuid.uuid4().hex[:12]}")
    name: str = ""
    category: str = ""
    description: str = "Regulatory reporting for cross-border remittances"
    value: float = 0.0
    priority: int = 1
    status: str = "ACTIVE"
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    updated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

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


class PaymentRemittanceRegulatoryR255:
    def __init__(self) -> None:
        self._items = ScaffoldPersistedDict('payment_remittance_regulatory_r255', PaymentRemittanceRegulatoryR255Item, id_field='item_id')
        self._initialized_at = datetime.now(timezone.utc).isoformat()
        self._operation_count = 0

    def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a production POST request with idempotency."""
        url = f"{API_BASE_URL}/remittance/regulatory/{path}"
        headers = {
            "Content-Type": "application/json",
            "X-Idempotency-Key": str(uuid.uuid4()),
            "X-KoreNet-Service": "PaymentRemittanceRegulatoryR255",
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=15)
        if resp.status_code not in [200, 201, 202]:
            raise RuntimeError(
                f"PaymentRemittanceRegulatoryR255 {path} failed: "
                f"HTTP {resp.status_code} — {resp.text[:300]}"
            )
        return resp.json()

    def create(self, **kwargs: Any) -> PaymentRemittanceRegulatoryR255Item:
        valid_fields = {f.name for f in fields(PaymentRemittanceRegulatoryR255Item)} - {
            "item_id",
            "created_at",
            "updated_at",
        }
        filtered = {k: v for k, v in kwargs.items() if k in valid_fields}
        item = PaymentRemittanceRegulatoryR255Item(**filtered)

        payload = item.to_dict()
        result = self._post("create", payload)
        item.status = result["status"]
        item.item_id = result["item_id"]

        self._items[item.item_id] = item
        self._operation_count += 1
        logger.info(
            "PaymentRemittanceRegulatoryR255 created item %s (status=%s)",
            item.item_id,
            item.status,
        )
        return item

    def get(self, item_id: str) -> Optional[PaymentRemittanceRegulatoryR255Item]:
        return self._items.get(item_id)

    def list_all(self) -> List[PaymentRemittanceRegulatoryR255Item]:
        return list(self._items.values())

    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._items.values())
        status_breakdown: Dict[str, int] = {}
        for i in items:
            s = i.status
            status_breakdown[s] = status_breakdown.get(s, 0) + 1
        return {
            "service": "PaymentRemittanceRegulatoryR255",
            "total": len(items),
            "operation_count": self._operation_count,
            "initialized_at": self._initialized_at,
            "items": [i.to_dict() for i in items],
            "status_breakdown": status_breakdown,
        }
