"""
Tenant Data Residency - Round 15 Feature 2.
Per-tenant data residency enforcement with region-specific storage.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class DataRegion(Enum):
    ZA_SOUTH = "ZA_SOUTH"
    ZA_NORTH = "ZA_NORTH"
    EU_WEST = "EU_WEST"
    US_EAST = "US_EAST"
    SADC = "SADC"

class ResidencyStatus(Enum):
    COMPLIANT = "COMPLIANT"
    NON_COMPLIANT = "NON_COMPLIANT"
    MIGRATING = "MIGRATING"

@dataclass
class ResidencyPolicy:
    policy_id: str = field(default_factory=lambda: f"RDP-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    primary_region: DataRegion = DataRegion.ZA_SOUTH
    allowed_regions: List[DataRegion] = field(default_factory=list)
    status: ResidencyStatus = ResidencyStatus.COMPLIANT
    data_categories: List[str] = field(default_factory=lambda: ["PII", "FINANCIAL", "AUDIT"])
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"policy_id": self.policy_id, "tenant_id": self.tenant_id, "primary_region": self.primary_region.value, "allowed_regions": [r.value for r in self.allowed_regions], "status": self.status.value, "data_categories": self.data_categories, "created_at": self.created_at}

@dataclass
class ResidencyCheck:
    check_id: str = field(default_factory=lambda: f"RDC-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    data_region: str = ""
    compliant: bool = False
    reason: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"check_id": self.check_id, "tenant_id": self.tenant_id, "data_region": self.data_region, "compliant": self.compliant, "reason": self.reason, "created_at": self.created_at}

class TenantDataResidency:
    """Per-tenant data residency enforcement."""
    def __init__(self) -> None:
        self._policies: Dict[str, ResidencyPolicy] = {}
        self._checks: List[ResidencyCheck] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_policy(self, tenant_id: str, primary_region: str = "ZA_SOUTH", allowed_regions: Optional[List[str]] = None) -> ResidencyPolicy:
        pr = DataRegion(primary_region)
        allowed = [DataRegion(r) for r in (allowed_regions or [primary_region])]
        if pr not in allowed: allowed.append(pr)
        policy = ResidencyPolicy(tenant_id=tenant_id, primary_region=pr, allowed_regions=allowed)
        self._policies[policy.policy_id] = policy
        return policy

    def check_compliance(self, tenant_id: str, data_region: str) -> ResidencyCheck:
        policies = [p for p in self._policies.values() if p.tenant_id == tenant_id]
        check = ResidencyCheck(tenant_id=tenant_id, data_region=data_region)
        if not policies:
            check.compliant = True
            check.reason = "No residency policy configured"
        else:
            policy = policies[0]
            try:
                region = DataRegion(data_region)
                if region in policy.allowed_regions:
                    check.compliant = True
                    check.reason = "Region is in allowed list"
                else:
                    check.compliant = False
                    check.reason = f"Region {data_region} not in allowed regions"
            except ValueError:
                check.compliant = False
                check.reason = f"Unknown region: {data_region}"
        self._checks.append(check)
        return check

    def get_policy(self, policy_id: str) -> Optional[ResidencyPolicy]:
        return self._policies.get(policy_id)

    def get_policy_by_tenant(self, tenant_id: str) -> Optional[ResidencyPolicy]:
        return next((p for p in self._policies.values() if p.tenant_id == tenant_id), None)

    def list_policies(self) -> List[ResidencyPolicy]:
        return list(self._policies.values())

    def get_dashboard(self) -> Dict[str, Any]:
        all_p = list(self._policies.values())
        return {"total_policies": len(all_p), "compliant": sum(1 for p in all_p if p.status == ResidencyStatus.COMPLIANT), "non_compliant": sum(1 for p in all_p if p.status == ResidencyStatus.NON_COMPLIANT), "total_checks": len(self._checks), "compliant_checks": sum(1 for c in self._checks if c.compliant), "initialized_at": self._initialized_at}
