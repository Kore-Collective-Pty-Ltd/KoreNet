"""Dynamic Compliance Rules - Round 22 Feature 6"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class DynamicRule:
    rule_id: str = field(default_factory=lambda: f"DCR-{uuid.uuid4().hex[:10]}")
    name: str = ""
    condition: str = ""
    action: str = "FLAG"
    priority: int = 0
    enabled: bool = True
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"rule_id": self.rule_id, "name": self.name, "condition": self.condition, "action": self.action, "priority": self.priority, "enabled": self.enabled, "tenant_id": self.tenant_id, "created_at": self.created_at}

class DynamicComplianceRules:
    """Manages dynamic compliance rules."""
    def __init__(self) -> None:
        self._store: Dict[str, DynamicRule] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, name: str = "", condition: str = "", action: str = "", priority: int = 0, enabled: bool = True, tenant_id: str = "") -> DynamicRule:
        item = DynamicRule(name=name, condition=condition, action=action, priority=priority, enabled=enabled, tenant_id=tenant_id)
        self._store[item.rule_id] = item
        return item
    def get(self, rule_id: str) -> Optional[DynamicRule]:
        return self._store.get(rule_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[DynamicRule]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
