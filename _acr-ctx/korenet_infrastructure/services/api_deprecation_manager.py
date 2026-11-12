"""
API Deprecation Manager - Round 17 Feature 4.
Track API version deprecation with migration guides.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class DeprecationStatus(Enum):
    ACTIVE = "ACTIVE"
    DEPRECATED = "DEPRECATED"
    SUNSET = "SUNSET"
    REMOVED = "REMOVED"

@dataclass
class APIVersion:
    version_id: str = field(default_factory=lambda: f"AVR-{uuid.uuid4().hex[:10]}")
    version: str = ""
    status: DeprecationStatus = DeprecationStatus.ACTIVE
    deprecated_at: str = ""
    sunset_date: str = ""
    migration_guide: str = ""
    replacement_version: str = ""
    active_consumers: int = 0
    request_count: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"version_id": self.version_id, "version": self.version, "status": self.status.value, "deprecated_at": self.deprecated_at, "sunset_date": self.sunset_date, "replacement_version": self.replacement_version, "active_consumers": self.active_consumers, "request_count": self.request_count, "created_at": self.created_at}

class APIDeprecationManager:
    """Track API version deprecation."""
    def __init__(self) -> None:
        self._versions: Dict[str, APIVersion] = {}
        self._version_map: Dict[str, str] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def register_version(self, version: str) -> APIVersion:
        ver = APIVersion(version=version)
        self._versions[ver.version_id] = ver
        self._version_map[version] = ver.version_id
        return ver

    def deprecate_version(self, version: str, sunset_date: str = "", replacement_version: str = "", migration_guide: str = "") -> APIVersion:
        vid = self._version_map.get(version)
        if not vid: raise ValueError(f"Version {version} not found")
        ver = self._versions[vid]
        ver.status = DeprecationStatus.DEPRECATED
        ver.deprecated_at = datetime.now(timezone.utc).isoformat()
        ver.sunset_date = sunset_date
        ver.replacement_version = replacement_version
        ver.migration_guide = migration_guide
        return ver

    def sunset_version(self, version: str) -> APIVersion:
        vid = self._version_map.get(version)
        if not vid: raise ValueError(f"Version {version} not found")
        self._versions[vid].status = DeprecationStatus.SUNSET
        return self._versions[vid]

    def record_usage(self, version: str, tenant_id: str = "") -> APIVersion:
        vid = self._version_map.get(version)
        if not vid: raise ValueError(f"Version {version} not found")
        ver = self._versions[vid]
        ver.request_count += 1
        return ver

    def check_version(self, version: str) -> Dict[str, Any]:
        vid = self._version_map.get(version)
        if not vid: return {"version": version, "status": "UNKNOWN"}
        ver = self._versions[vid]
        return {"version": version, "status": ver.status.value, "deprecated": ver.status != DeprecationStatus.ACTIVE, "sunset_date": ver.sunset_date, "replacement": ver.replacement_version, "migration_guide": ver.migration_guide}

    def list_versions(self, status: Optional[str] = None) -> List[APIVersion]:
        versions = list(self._versions.values())
        if status:
            try:
                s = DeprecationStatus(status)
                versions = [v for v in versions if v.status == s]
            except ValueError: pass
        return versions

    def get_dashboard(self) -> Dict[str, Any]:
        all_v = list(self._versions.values())
        return {"total_versions": len(all_v), "active": sum(1 for v in all_v if v.status == DeprecationStatus.ACTIVE), "deprecated": sum(1 for v in all_v if v.status == DeprecationStatus.DEPRECATED), "sunset": sum(1 for v in all_v if v.status == DeprecationStatus.SUNSET), "initialized_at": self._initialized_at}
