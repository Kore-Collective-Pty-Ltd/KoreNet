"""Transaction Tag Manager - Round 18 Feature 8"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class TransactionTag:
    tag_id: str = field(default_factory=lambda: f"TAG-{uuid.uuid4().hex[:10]}")
    name: str = ""
    description: str = ""
    color: str = "#000000"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"tag_id": self.tag_id, "name": self.name, "description": self.description, "color": self.color, "tenant_id": self.tenant_id, "created_at": self.created_at}

class TransactionTagManager:
    """Manages transaction tag manager."""
    def __init__(self) -> None:
        self._store: Dict[str, TransactionTag] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, name: str = "", description: str = "", color: str = "", tenant_id: str = "") -> TransactionTag:
        item = TransactionTag(name=name, description=description, color=color, tenant_id=tenant_id)
        self._store[item.tag_id] = item
        return item
    def get(self, tag_id: str) -> Optional[TransactionTag]:
        return self._store.get(tag_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[TransactionTag]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
