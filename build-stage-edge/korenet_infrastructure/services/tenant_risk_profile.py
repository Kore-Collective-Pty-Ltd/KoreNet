"""Tenant Risk Profile - Round 29 Feature 2"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class RiskProfile:
    profile_id: str = field(default_factory=lambda: f"TRP-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    risk_score: float = 0.0
    risk_category: str = "LOW"
    factors: List[str] = field(default_factory=list)
    last_assessed_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"profile_id": self.profile_id, "tenant_id": self.tenant_id, "risk_score": self.risk_score, "risk_category": self.risk_category, "factors": self.factors, "last_assessed_at": self.last_assessed_at, "created_at": self.created_at}

class TenantRiskProfile:
    """Manages tenant risk profile."""
    def __init__(self) -> None:
        self._store: Dict[str, RiskProfile] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", risk_score: float = 0.0, risk_category: str = "", factors: Optional[List] = None, last_assessed_at: str = "") -> RiskProfile:
        item = RiskProfile(tenant_id=tenant_id, risk_score=risk_score, risk_category=risk_category, factors=factors or [], last_assessed_at=last_assessed_at)
        self._store[item.profile_id] = item
        return item
    def get(self, profile_id: str) -> Optional[RiskProfile]:
        return self._store.get(profile_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[RiskProfile]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
