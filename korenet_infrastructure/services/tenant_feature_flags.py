"""
Tenant Feature Flags - Round 17 Feature 2.
Per-tenant feature flag management with gradual rollout.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import hashlib, uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class FlagStatus(Enum):
    ENABLED = "ENABLED"
    DISABLED = "DISABLED"
    ROLLOUT = "ROLLOUT"

@dataclass
class FeatureFlag:
    flag_id: str = field(default_factory=lambda: f"FFG-{uuid.uuid4().hex[:10]}")
    name: str = ""
    description: str = ""
    status: FlagStatus = FlagStatus.DISABLED
    rollout_percentage: float = 0.0
    enabled_tenants: List[str] = field(default_factory=list)
    disabled_tenants: List[str] = field(default_factory=list)
    evaluation_count: int = 0
    enabled_count: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"flag_id": self.flag_id, "name": self.name, "description": self.description, "status": self.status.value, "rollout_percentage": self.rollout_percentage, "enabled_tenants": len(self.enabled_tenants), "evaluation_count": self.evaluation_count, "enabled_count": self.enabled_count, "created_at": self.created_at}

class TenantFeatureFlags:
    """Per-tenant feature flag management."""
    def __init__(self) -> None:
        self._flags: Dict[str, FeatureFlag] = {}
        self._name_map: Dict[str, str] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_flag(self, name: str, description: str = "", status: str = "DISABLED", rollout_percentage: float = 0.0) -> FeatureFlag:
        flag = FeatureFlag(name=name, description=description, status=FlagStatus(status), rollout_percentage=rollout_percentage)
        self._flags[flag.flag_id] = flag
        self._name_map[name] = flag.flag_id
        return flag

    def evaluate(self, flag_name: str, tenant_id: str) -> bool:
        flag_id = self._name_map.get(flag_name)
        if not flag_id or flag_id not in self._flags: return False
        flag = self._flags[flag_id]
        flag.evaluation_count += 1
        if tenant_id in flag.disabled_tenants: return False
        if flag.status == FlagStatus.ENABLED or tenant_id in flag.enabled_tenants:
            flag.enabled_count += 1
            return True
        if flag.status == FlagStatus.ROLLOUT:
            bucket = int(hashlib.md5(f"{flag_name}:{tenant_id}".encode()).hexdigest()[:8], 16) % 100
            if bucket < flag.rollout_percentage:
                flag.enabled_count += 1
                return True
        return False

    def enable_for_tenant(self, flag_name: str, tenant_id: str) -> FeatureFlag:
        flag_id = self._name_map.get(flag_name)
        if not flag_id: raise ValueError(f"Flag '{flag_name}' not found")
        flag = self._flags[flag_id]
        if tenant_id not in flag.enabled_tenants: flag.enabled_tenants.append(tenant_id)
        return flag

    def disable_for_tenant(self, flag_name: str, tenant_id: str) -> FeatureFlag:
        flag_id = self._name_map.get(flag_name)
        if not flag_id: raise ValueError(f"Flag '{flag_name}' not found")
        flag = self._flags[flag_id]
        if tenant_id not in flag.disabled_tenants: flag.disabled_tenants.append(tenant_id)
        return flag

    def set_rollout(self, flag_name: str, percentage: float) -> FeatureFlag:
        flag_id = self._name_map.get(flag_name)
        if not flag_id: raise ValueError(f"Flag '{flag_name}' not found")
        flag = self._flags[flag_id]
        flag.rollout_percentage = percentage
        flag.status = FlagStatus.ROLLOUT
        return flag

    def update_flag(self, flag_name: str, status: Optional[str] = None) -> FeatureFlag:
        flag_id = self._name_map.get(flag_name)
        if not flag_id: raise ValueError(f"Flag '{flag_name}' not found")
        flag = self._flags[flag_id]
        if status: flag.status = FlagStatus(status)
        return flag

    def list_flags(self, status: Optional[str] = None) -> List[FeatureFlag]:
        flags = list(self._flags.values())
        if status:
            try:
                s = FlagStatus(status)
                flags = [f for f in flags if f.status == s]
            except ValueError: pass
        return flags

    def get_dashboard(self) -> Dict[str, Any]:
        all_f = list(self._flags.values())
        return {"total_flags": len(all_f), "enabled": sum(1 for f in all_f if f.status == FlagStatus.ENABLED), "rollout": sum(1 for f in all_f if f.status == FlagStatus.ROLLOUT), "total_evaluations": sum(f.evaluation_count for f in all_f), "total_enabled": sum(f.enabled_count for f in all_f), "initialized_at": self._initialized_at}
