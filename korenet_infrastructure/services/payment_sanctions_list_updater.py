"""Payment Sanctions List Updater - Round 26 Feature 3"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class SanctionsListVersion:
    version_id: str = field(default_factory=lambda: f"PSL-{uuid.uuid4().hex[:10]}")
    list_source: str = ""
    total_entries: int = 0
    new_entries: int = 0
    removed_entries: int = 0
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    status: str = "CURRENT"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"version_id": self.version_id, "list_source": self.list_source, "total_entries": self.total_entries, "new_entries": self.new_entries, "removed_entries": self.removed_entries, "updated_at": self.updated_at, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentSanctionsListUpdater:
    """Manages payment sanctions list updater."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-sanctions-list-updater", SanctionsListVersion)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, list_source: str = "", total_entries: int = 0, new_entries: int = 0, removed_entries: int = 0, updated_at: str = "", status: str = "", tenant_id: str = "") -> SanctionsListVersion:
        item = SanctionsListVersion(list_source=list_source, total_entries=total_entries, new_entries=new_entries, removed_entries=removed_entries, updated_at=updated_at, status=status, tenant_id=tenant_id)
        self._store[item.version_id] = item
        return item
    def get(self, version_id: str) -> Optional[SanctionsListVersion]:
        return self._store.get(version_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[SanctionsListVersion]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
