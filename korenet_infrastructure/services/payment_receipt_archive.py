"""Payment Receipt Archive - Round 28 Feature 5"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class ArchivedReceipt:
    archive_id: str = field(default_factory=lambda: f"RCA-{uuid.uuid4().hex[:10]}")
    receipt_id: str = ""
    kore_id: str = ""
    storage_path: str = ""
    archived_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"archive_id": self.archive_id, "receipt_id": self.receipt_id, "kore_id": self.kore_id, "storage_path": self.storage_path, "archived_at": self.archived_at, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentReceiptArchive:
    """Manages payment receipt archive."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-receipt-archive", ArchivedReceipt)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, receipt_id: str = "", kore_id: str = "", storage_path: str = "", archived_at: str = "", tenant_id: str = "") -> ArchivedReceipt:
        item = ArchivedReceipt(receipt_id=receipt_id, kore_id=kore_id, storage_path=storage_path, archived_at=archived_at, tenant_id=tenant_id)
        self._store[item.archive_id] = item
        return item
    def get(self, archive_id: str) -> Optional[ArchivedReceipt]:
        return self._store.get(archive_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[ArchivedReceipt]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
