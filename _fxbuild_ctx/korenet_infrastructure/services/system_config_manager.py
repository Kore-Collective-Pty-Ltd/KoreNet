"""
System Configuration Manager - Round 11 Feature 8.
Centralized config management with versioning and rollback.
"""
from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class ConfigEnvironment(Enum):
    DEVELOPMENT = "DEVELOPMENT"
    STAGING = "STAGING"
    PRODUCTION = "PRODUCTION"

@dataclass
class ConfigVersion:
    version_id: str = field(default_factory=lambda: f"VER-{uuid.uuid4().hex[:10]}")
    version: int = 1
    data: Dict[str, Any] = field(default_factory=dict)
    changed_by: str = ""
    change_reason: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"version_id": self.version_id, "version": self.version, "changed_by": self.changed_by, "change_reason": self.change_reason, "key_count": len(self.data), "created_at": self.created_at}

@dataclass
class ConfigEntry:
    key: str = ""
    value: Any = None
    environment: ConfigEnvironment = ConfigEnvironment.PRODUCTION
    description: str = ""
    encrypted: bool = False
    version: int = 1
    history: List[ConfigVersion] = field(default_factory=list)
    updated_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"key": self.key, "value": "***" if self.encrypted else self.value, "environment": self.environment.value, "description": self.description, "encrypted": self.encrypted, "version": self.version, "history_count": len(self.history), "updated_at": self.updated_at, "created_at": self.created_at}

class SystemConfigManager:
    """Centralized configuration management with versioning."""
    def __init__(self) -> None:
        self._configs: Dict[str, ConfigEntry] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def _make_key(self, key: str, environment: str) -> str:
        return f"{environment}:{key}"

    def set_config(self, key: str, value: Any, environment: str = "PRODUCTION", description: str = "", encrypted: bool = False, changed_by: str = "system", change_reason: str = "") -> ConfigEntry:
        env = ConfigEnvironment(environment)
        composite_key = self._make_key(key, environment)
        if composite_key in self._configs:
            entry = self._configs[composite_key]
            entry.history.append(ConfigVersion(version=entry.version, data={entry.key: entry.value}, changed_by=changed_by, change_reason=change_reason))
            entry.value = value
            entry.version += 1
            entry.updated_at = datetime.now(timezone.utc).isoformat()
            if description: entry.description = description
        else:
            entry = ConfigEntry(key=key, value=value, environment=env, description=description, encrypted=encrypted)
            self._configs[composite_key] = entry
        return entry

    def get_config(self, key: str, environment: str = "PRODUCTION") -> Optional[ConfigEntry]:
        return self._configs.get(self._make_key(key, environment))

    def get_value(self, key: str, environment: str = "PRODUCTION", default: Any = None) -> Any:
        entry = self.get_config(key, environment)
        return entry.value if entry else default

    def delete_config(self, key: str, environment: str = "PRODUCTION") -> ConfigEntry:
        composite_key = self._make_key(key, environment)
        if composite_key not in self._configs: raise ValueError(f"Config '{key}' not found in {environment}")
        return self._configs.pop(composite_key)

    def rollback(self, key: str, environment: str = "PRODUCTION", to_version: Optional[int] = None) -> ConfigEntry:
        composite_key = self._make_key(key, environment)
        if composite_key not in self._configs: raise ValueError(f"Config '{key}' not found")
        entry = self._configs[composite_key]
        if not entry.history: raise ValueError(f"No history for config '{key}'")
        if to_version is not None:
            target = next((h for h in entry.history if h.version == to_version), None)
            if not target: raise ValueError(f"Version {to_version} not found in history")
        else:
            target = entry.history[-1]
        old_value = entry.value
        entry.value = target.data.get(entry.key, entry.value)
        entry.version += 1
        entry.updated_at = datetime.now(timezone.utc).isoformat()
        entry.history.append(ConfigVersion(version=entry.version - 1, data={entry.key: old_value}, changed_by="system", change_reason=f"Rollback to version {target.version}"))
        return entry

    def list_configs(self, environment: Optional[str] = None) -> List[ConfigEntry]:
        configs = list(self._configs.values())
        if environment:
            try:
                env = ConfigEnvironment(environment)
                configs = [c for c in configs if c.environment == env]
            except ValueError: pass
        return sorted(configs, key=lambda c: c.key)

    def get_config_history(self, key: str, environment: str = "PRODUCTION") -> List[ConfigVersion]:
        entry = self.get_config(key, environment)
        return entry.history if entry else []

    def bulk_set(self, configs: Dict[str, Any], environment: str = "PRODUCTION", changed_by: str = "system") -> List[ConfigEntry]:
        return [self.set_config(key, value, environment, changed_by=changed_by) for key, value in configs.items()]

    def get_dashboard(self) -> Dict[str, Any]:
        all_configs = list(self._configs.values())
        env_counts: Dict[str, int] = {}
        for c in all_configs:
            env_counts[c.environment.value] = env_counts.get(c.environment.value, 0) + 1
        return {"total_configs": len(all_configs), "environments": env_counts, "encrypted_count": sum(1 for c in all_configs if c.encrypted), "total_versions": sum(c.version for c in all_configs), "configs_with_history": sum(1 for c in all_configs if c.history), "initialized_at": self._initialized_at}
