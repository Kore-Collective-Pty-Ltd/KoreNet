"""Tenant Data Masking - Round 33 Feature 6"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class MaskingRule:
    rule_id: str = field(default_factory=lambda: f"TDM-{uuid.uuid4().hex[:10]}")
    field_name: str = ""
    masking_type: str = "PARTIAL"
    pattern: str = ""
    active: bool = True
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"rule_id": self.rule_id, "field_name": self.field_name, "masking_type": self.masking_type, "pattern": self.pattern, "active": self.active, "tenant_id": self.tenant_id, "created_at": self.created_at}

class TenantDataMasking:
    """Manages tenant data masking."""
    def __init__(self) -> None:
        self._store: Dict[str, MaskingRule] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, field_name: str = "", masking_type: str = "", pattern: str = "", active: bool = True, tenant_id: str = "") -> MaskingRule:
        item = MaskingRule(field_name=field_name, masking_type=masking_type, pattern=pattern, active=active, tenant_id=tenant_id)
        self._store[item.rule_id] = item
        return item
    def get(self, rule_id: str) -> Optional[MaskingRule]:
        return self._store.get(rule_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[MaskingRule]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
