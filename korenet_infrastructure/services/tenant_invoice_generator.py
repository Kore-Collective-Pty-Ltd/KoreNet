"""Tenant Invoice Generator - Round 24 Feature 6"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class TenantInvoice:
    invoice_id: str = field(default_factory=lambda: f"TIG-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    period_start: str = ""
    period_end: str = ""
    total_amount_zar: float = 0.0
    line_items: List[Dict[str, Any]] = field(default_factory=list)
    status: str = "DRAFT"
    due_date: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"invoice_id": self.invoice_id, "tenant_id": self.tenant_id, "period_start": self.period_start, "period_end": self.period_end, "total_amount_zar": self.total_amount_zar, "line_items": self.line_items, "status": self.status, "due_date": self.due_date, "created_at": self.created_at}

class TenantInvoiceGenerator:
    """Manages tenant invoice generator."""
    def __init__(self) -> None:
        self._store: Dict[str, TenantInvoice] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", period_start: str = "", period_end: str = "", total_amount_zar: float = 0.0, line_items: Optional[List] = None, status: str = "", due_date: str = "") -> TenantInvoice:
        item = TenantInvoice(tenant_id=tenant_id, period_start=period_start, period_end=period_end, total_amount_zar=total_amount_zar, line_items=line_items or [], status=status, due_date=due_date)
        self._store[item.invoice_id] = item
        return item
    def get(self, invoice_id: str) -> Optional[TenantInvoice]:
        return self._store.get(invoice_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[TenantInvoice]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
