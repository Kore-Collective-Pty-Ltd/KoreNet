"""Tenant Compliance Scorecard - Round 23 Feature 6"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class ComplianceScorecard:
    scorecard_id: str = field(default_factory=lambda: f"TCS-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    overall_score: float = 0.0
    aml_score: float = 0.0
    kyc_score: float = 0.0
    sanctions_score: float = 0.0
    last_assessed_at: str = ""
    status: str = "PENDING"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"scorecard_id": self.scorecard_id, "tenant_id": self.tenant_id, "overall_score": self.overall_score, "aml_score": self.aml_score, "kyc_score": self.kyc_score, "sanctions_score": self.sanctions_score, "last_assessed_at": self.last_assessed_at, "status": self.status, "created_at": self.created_at}

class TenantComplianceScorecard:
    """Manages tenant compliance scorecard."""
    def __init__(self) -> None:
        self._store: Dict[str, ComplianceScorecard] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", overall_score: float = 0.0, aml_score: float = 0.0, kyc_score: float = 0.0, sanctions_score: float = 0.0, last_assessed_at: str = "", status: str = "") -> ComplianceScorecard:
        item = ComplianceScorecard(tenant_id=tenant_id, overall_score=overall_score, aml_score=aml_score, kyc_score=kyc_score, sanctions_score=sanctions_score, last_assessed_at=last_assessed_at, status=status)
        self._store[item.scorecard_id] = item
        return item
    def get(self, scorecard_id: str) -> Optional[ComplianceScorecard]:
        return self._store.get(scorecard_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[ComplianceScorecard]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
