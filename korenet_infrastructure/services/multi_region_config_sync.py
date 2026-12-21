"""
Multi-Region Config Sync - Round 14 Feature 2.
Cross-region configuration replication with conflict resolution.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class SyncStatus(Enum):
    IN_SYNC = "IN_SYNC"
    SYNCING = "SYNCING"
    CONFLICT = "CONFLICT"
    STALE = "STALE"

class ConflictStrategy(Enum):
    LATEST_WINS = "LATEST_WINS"
    PRIMARY_WINS = "PRIMARY_WINS"
    MANUAL = "MANUAL"

@dataclass
class RegionConfig:
    region_id: str = ""
    configs: Dict[str, Any] = field(default_factory=dict)
    version: int = 0
    is_primary: bool = False
    last_sync_at: str = ""
    status: SyncStatus = SyncStatus.IN_SYNC

@dataclass
class SyncEvent:
    event_id: str = field(default_factory=lambda: f"SYN-{uuid.uuid4().hex[:10]}")
    source_region: str = ""
    target_region: str = ""
    keys_synced: int = 0
    conflicts: int = 0
    status: str = "COMPLETED"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"event_id": self.event_id, "source_region": self.source_region, "target_region": self.target_region, "keys_synced": self.keys_synced, "conflicts": self.conflicts, "status": self.status, "created_at": self.created_at}

class MultiRegionConfigSync:
    """Cross-region configuration replication."""
    def __init__(self, conflict_strategy: str = "LATEST_WINS") -> None:
        self._regions: Dict[str, RegionConfig] = {}
        self._events: List[SyncEvent] = []
        self._strategy = ConflictStrategy(conflict_strategy)
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def register_region(self, region_id: str, is_primary: bool = False) -> RegionConfig:
        rc = RegionConfig(region_id=region_id, is_primary=is_primary)
        self._regions[region_id] = rc
        return rc

    def set_config(self, region_id: str, key: str, value: Any) -> None:
        if region_id not in self._regions: raise ValueError(f"Region {region_id} not found")
        self._regions[region_id].configs[key] = value
        self._regions[region_id].version += 1

    def sync_regions(self, source: str, target: str) -> SyncEvent:
        if source not in self._regions: raise ValueError(f"Region {source} not found")
        if target not in self._regions: raise ValueError(f"Region {target} not found")
        src = self._regions[source]
        tgt = self._regions[target]
        conflicts = 0
        synced = 0
        for key, value in src.configs.items():
            if key in tgt.configs and tgt.configs[key] != value:
                if self._strategy == ConflictStrategy.LATEST_WINS or self._strategy == ConflictStrategy.PRIMARY_WINS:
                    tgt.configs[key] = value
                    synced += 1
                else:
                    conflicts += 1
            else:
                tgt.configs[key] = value
                synced += 1
        tgt.version = src.version
        tgt.last_sync_at = datetime.now(timezone.utc).isoformat()
        tgt.status = SyncStatus.CONFLICT if conflicts > 0 else SyncStatus.IN_SYNC
        event = SyncEvent(source_region=source, target_region=target, keys_synced=synced, conflicts=conflicts)
        self._events.append(event)
        return event

    def get_region(self, region_id: str) -> Optional[RegionConfig]:
        return self._regions.get(region_id)

    def list_regions(self) -> List[str]:
        return list(self._regions.keys())

    def list_sync_events(self, limit: int = 50) -> List[SyncEvent]:
        return self._events[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_regions": len(self._regions), "total_syncs": len(self._events), "total_conflicts": sum(e.conflicts for e in self._events), "regions_in_sync": sum(1 for r in self._regions.values() if r.status == SyncStatus.IN_SYNC), "initialized_at": self._initialized_at}
