"""Payment Cross-Border Validator - Round 29 Feature 1"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class CrossBorderValidation:
    validation_id: str = field(default_factory=lambda: f"CBV-{uuid.uuid4().hex[:10]}")
    source_country: str = "ZA"
    target_country: str = ""
    amount_zar: float = 0.0
    requires_sarb_approval: bool = False
    valid: bool = False
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"validation_id": self.validation_id, "source_country": self.source_country, "target_country": self.target_country, "amount_zar": self.amount_zar, "requires_sarb_approval": self.requires_sarb_approval, "valid": self.valid, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentCrossBorderValidator:
    """Manages payment cross-border validator."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-cross-border-validator", CrossBorderValidation)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, source_country: str = "", target_country: str = "", amount_zar: float = 0.0, requires_sarb_approval: bool = False, valid: bool = False, tenant_id: str = "") -> CrossBorderValidation:
        item = CrossBorderValidation(source_country=source_country, target_country=target_country, amount_zar=amount_zar, requires_sarb_approval=requires_sarb_approval, valid=valid, tenant_id=tenant_id)
        self._store[item.validation_id] = item
        return item
    def get(self, validation_id: str) -> Optional[CrossBorderValidation]:
        return self._store.get(validation_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[CrossBorderValidation]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
